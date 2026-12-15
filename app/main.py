import csv, io, json, os, secrets, threading, time
from collections import Counter, defaultdict

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import db
from .diagnose import diagnose, judge
from .guard import enforce
from .rule_checker import run_checks
from .security import hash_password, make_token, read_token, verify_password

ROOT = os.path.dirname(os.path.dirname(__file__))
SEED = os.path.join(ROOT, "seed")
DEFAULT_MODEL = "claude-sonnet-5-5"
app = FastAPI(title="NetSage AI", version="2.0")
db.init()
_hits, _running = defaultdict(list), set()


def seed_cases():
    if db.q("SELECT 1 FROM cases LIMIT 1", one=True):
        return
    with open(os.path.join(SEED, "cases.csv"), encoding="utf-8") as f, db.conn() as c:
        for r in csv.DictReader(f):
            with open(os.path.join(SEED, r["show_output_file"]), encoding="utf-8") as so:
                out = so.read()
            c.execute("INSERT INTO cases VALUES(?,?,?,?,?,?,?,?,?,?)", (r["case_id"], r["topology_note"], r["symptom"], out, r["expected_fault"],
                      r["osi_layer"], r["concept_tag"], r["severity"], r["next_command"], r["fix_steps"]))


seed_cases()


class Creds(BaseModel):
    username: str = ""
    password: str = ""


def user_out(u):
    return {"id": u["id"], "username": u["username"], "is_guest": bool(u["is_guest"]), "server_key": bool(os.environ.get("ANTHROPIC_API_KEY"))}


def current_user(authorization: str = Header(default="")):
    uid = read_token(authorization.removeprefix("Bearer ").strip()) if authorization else None
    u = db.q("SELECT * FROM users WHERE id=?", (uid,), one=True) if uid else None
    if not u:
        raise HTTPException(401, "Not authenticated")
    return u


@app.post("/api/auth/signup")
def signup(c: Creds):
    name = c.username.strip().lower()
    if len(name) < 3 or len(c.password) < 6:
        raise HTTPException(400, "Username needs 3+ chars and password 6+ chars")
    if db.q("SELECT 1 FROM users WHERE username=?", (name,), one=True):
        raise HTTPException(400, "Username already taken")
    uid = db.run("INSERT INTO users(username,pw) VALUES(?,?)", (name, hash_password(c.password)))
    return {"token": make_token(uid), "user": user_out(db.q("SELECT * FROM users WHERE id=?", (uid,), one=True))}


@app.post("/api/auth/login")
def login(c: Creds):
    u = db.q("SELECT * FROM users WHERE username=?", (c.username.strip().lower(),), one=True)
    if not u or not verify_password(c.password, u["pw"]):
        raise HTTPException(400, "Wrong username or password")
    return {"token": make_token(u["id"]), "user": user_out(u)}


@app.post("/api/auth/demo")
def demo():
    uid = db.run("INSERT INTO users(username,pw,is_guest) VALUES(?,?,1)", ("guest-" + secrets.token_hex(3), hash_password(secrets.token_hex(8))))
    return {"token": make_token(uid), "user": user_out(db.q("SELECT * FROM users WHERE id=?", (uid,), one=True))}


@app.get("/api/me")
def me(u=Depends(current_user)):
    return user_out(u)


@app.get("/api/health")
def health():
    return {"status": "ok"}


# ---------------------------------------------------------------- cases
@app.get("/api/cases")
def cases(u=Depends(current_user)):
    return db.q("SELECT case_id,topology,symptom,concept,osi_layer,severity FROM cases ORDER BY case_id")


@app.get("/api/cases/{cid}")
def case(cid: str, u=Depends(current_user)):
    row = db.q("SELECT * FROM cases WHERE case_id=?", (cid,), one=True)
    if not row:
        raise HTTPException(404, "Case not found")
    return row


# ------------------------------------------------------------ diagnoses
def client_for(key):
    from anthropic import Anthropic
    return Anthropic(api_key=key)


def need_key(x_api_key):
    key = x_api_key or os.environ.get("ANTHROPIC_API_KEY", "")
    if not key:
        raise HTTPException(400, "Add your Anthropic API key (top right) to run AI diagnoses.")
    return key


def rate_limit(uid, cost=1, limit=80):
    now = time.time()
    _hits[uid] = [t for t in _hits[uid] if now - t < 3600]
    if len(_hits[uid]) + cost > limit:
        raise HTTPException(429, f"Rate limit: {limit} AI calls per hour")
    _hits[uid] += [now] * cost


class DiagIn(BaseModel):
    case_id: str | None = None
    topology: str = ""
    symptom: str = ""
    show_output: str = ""


def store(uid, case_id, title, topology, symptom, show_output, model, client, judge_with=None):
    raw = diagnose(client, model, topology, symptom, show_output)
    result, flags = enforce(raw, show_output)
    jd = judge(client, model, judge_with, result["root_cause"]) if judge_with else None
    return result, flags, jd


@app.post("/api/diagnose")
def run_diagnosis(b: DiagIn, u=Depends(current_user), x_api_key: str = Header(default=""), x_model: str = Header(default="")):
    key, model = need_key(x_api_key), x_model or DEFAULT_MODEL
    if b.case_id:
        c = db.q("SELECT * FROM cases WHERE case_id=?", (b.case_id,), one=True)
        if not c:
            raise HTTPException(404, "Case not found")
        topology, symptom, output, title = c["topology"], c["symptom"], c["show_output"], f"{c['case_id']} · {c['concept']}"
    else:
        topology, symptom, output = b.topology.strip()[:300], b.symptom.strip(), b.show_output.strip()
        if not (5 <= len(symptom) <= 1000) or not (10 <= len(output) <= 20000):
            raise HTTPException(400, "Provide a symptom (5-1000 chars) and show-command output (10-20,000 chars)")
        title = "Custom: " + symptom[:50]
    rate_limit(u["id"])
    try:
        result, flags, _ = store(u["id"], b.case_id, title, topology, symptom, output, model, client_for(key))
    except Exception as e:
        raise HTTPException(502, f"Diagnosis failed: {str(e)[:200]}")
    did = db.run("INSERT INTO diagnoses(user_id,case_id,title,symptom,show_output,result,flags,model) VALUES(?,?,?,?,?,?,?,?)",
                 (u["id"], b.case_id, title, symptom, output, json.dumps(result), json.dumps(flags), model))
    return get_diag(did, u)


def get_diag(did, u):
    d = db.q("""SELECT d.*, r.verdict, r.note, r.corrected FROM diagnoses d LEFT JOIN reviews r ON r.diagnosis_id=d.id
                WHERE d.id=? AND d.user_id=?""", (did, u["id"]), one=True)
    if not d:
        raise HTTPException(404, "Diagnosis not found")
    d["result"], d["flags"], d["judge"] = json.loads(d["result"]), json.loads(d["flags"] or "[]"), json.loads(d["judge"]) if d["judge"] else None
    return d


@app.get("/api/diagnoses")
def diagnoses(u=Depends(current_user)):
    rows = db.q("""SELECT d.id,d.title,d.case_id,d.model,d.created,d.flags,d.run_id,d.result,r.verdict FROM diagnoses d
                   LEFT JOIN reviews r ON r.diagnosis_id=d.id WHERE d.user_id=? ORDER BY d.id DESC LIMIT 200""", (u["id"],))
    for r in rows:
        r["flags"], res = json.loads(r["flags"] or "[]"), json.loads(r.pop("result"))
        r["confidence"], r["root_cause"] = res.get("confidence"), res.get("root_cause")
    return rows


@app.get("/api/diagnoses/{did}")
def diagnosis(did: int, u=Depends(current_user)):
    return get_diag(did, u)


class ReviewIn(BaseModel):
    verdict: str
    note: str = ""
    corrected: str = ""


@app.post("/api/diagnoses/{did}/review")
def review(did: int, b: ReviewIn, u=Depends(current_user)):
    get_diag(did, u)
    if b.verdict not in ("accepted", "edited", "rejected"):
        raise HTTPException(400, "Verdict must be accepted, edited or rejected")
    if b.verdict == "edited" and not b.corrected.strip():
        raise HTTPException(400, "Describe the correction when editing")
    db.run("INSERT INTO reviews(diagnosis_id,user_id,verdict,note,corrected) VALUES(?,?,?,?,?) ON CONFLICT(diagnosis_id) DO UPDATE SET verdict=excluded.verdict, note=excluded.note, corrected=excluded.corrected",
           (did, u["id"], b.verdict, b.note[:1000], b.corrected[:2000]))
    return get_diag(did, u)


@app.get("/api/reviews/export", response_class=PlainTextResponse)
def export_reviews(u=Depends(current_user)):
    rows = db.q("""SELECT d.id, d.title, d.created, d.result, r.verdict, r.note, r.corrected FROM diagnoses d JOIN reviews r ON r.diagnosis_id=d.id
                   WHERE d.user_id=? ORDER BY d.id""", (u["id"],))
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["diagnosis_id", "title", "created", "ai_root_cause", "confidence", "verdict", "reviewer_note", "correction"])
    for r in rows:
        res = json.loads(r["result"])
        w.writerow([r["id"], r["title"], r["created"], res["root_cause"], res["confidence"], r["verdict"], r["note"], r["corrected"]])
    return out.getvalue()


# --------------------------------------------------------- rule checker
@app.get("/api/rules/sample")
def rules_sample(u=Depends(current_user)):
    with open(os.path.join(SEED, "lab_inventory.json"), encoding="utf-8") as f:
        return json.load(f)


class RuleIn(BaseModel):
    inventory: dict


@app.post("/api/rules/check")
def rules_check(b: RuleIn, u=Depends(current_user)):
    if len(json.dumps(b.inventory)) > 200_000:
        raise HTTPException(413, "Inventory too large")
    try:
        return {"findings": run_checks(b.inventory)}
    except Exception as e:
        raise HTTPException(400, f"Inventory does not match the expected structure ({type(e).__name__}: {e})")


# ----------------------------------------------------------- evaluation
class EvalIn(BaseModel):
    n: int = 8


def _eval_worker(run_id, uid, key, model, case_rows):
    cl = client_for(key)
    try:
        for c in case_rows:
            result, flags, jd = store(uid, c["case_id"], f"{c['case_id']} · {c['concept']}", c["topology"], c["symptom"], c["show_output"], model, cl, judge_with=c["expected_fault"])
            db.run("INSERT INTO diagnoses(user_id,case_id,title,symptom,show_output,result,flags,model,judge,run_id) VALUES(?,?,?,?,?,?,?,?,?,?)",
                   (uid, c["case_id"], f"{c['case_id']} · {c['concept']}", c["symptom"], c["show_output"], json.dumps(result), json.dumps(flags), model, json.dumps(jd), run_id))
            db.run("UPDATE eval_runs SET done=done+1 WHERE id=?", (run_id,))
        db.run("UPDATE eval_runs SET status='done' WHERE id=?", (run_id,))
    except Exception as e:
        db.run("UPDATE eval_runs SET status='failed', error=? WHERE id=?", (str(e)[:300], run_id))
    finally:
        _running.discard(uid)


@app.post("/api/eval/run")
def start_eval(b: EvalIn, u=Depends(current_user), x_api_key: str = Header(default=""), x_model: str = Header(default="")):
    key, model = need_key(x_api_key), x_model or DEFAULT_MODEL
    if u["id"] in _running:
        raise HTTPException(409, "An evaluation is already running")
    n = max(1, min(b.n, 32))
    rate_limit(u["id"], cost=n * 2, limit=200)
    allc = db.q("SELECT * FROM cases ORDER BY case_id")
    step = max(1, len(allc) // n)
    rows = (allc[::step] if n < len(allc) else allc)[:n]  # evenly spaced so every fault family is sampled
    rid = db.run("INSERT INTO eval_runs(user_id,model,total) VALUES(?,?,?)", (u["id"], model, len(rows)))
    _running.add(u["id"])
    threading.Thread(target=_eval_worker, args=(rid, u["id"], key, model, rows), daemon=True).start()
    return {"run_id": rid}


def run_summary(rid, u):
    run = db.q("SELECT * FROM eval_runs WHERE id=? AND user_id=?", (rid, u["id"]), one=True)
    if not run:
        raise HTTPException(404, "Run not found")
    rows = db.q("SELECT d.id,d.case_id,d.title,d.result,d.judge,d.flags FROM diagnoses d WHERE d.run_id=? ORDER BY d.id", (rid,))
    items, verdicts, calib = [], Counter(), defaultdict(Counter)
    for r in rows:
        res, jd = json.loads(r["result"]), json.loads(r["judge"]) if r["judge"] else {"verdict": "miss", "reason": ""}
        verdicts[jd["verdict"]] += 1
        calib[res["confidence"]][jd["verdict"]] += 1
        items.append({"id": r["id"], "case_id": r["case_id"], "title": r["title"], "root_cause": res["root_cause"], "confidence": res["confidence"], "verdict": jd["verdict"],
                      "reason": jd["reason"], "flags": json.loads(r["flags"] or "[]")})
    n = len(items)
    return {"run": run, "n": n, "match": verdicts["match"], "partial": verdicts["partial"], "miss": verdicts["miss"],
            "accuracy": verdicts["match"] / n if n else None, "calibration": {k: dict(v) for k, v in calib.items()}, "items": items}


@app.get("/api/eval/runs")
def eval_runs(u=Depends(current_user)):
    runs = db.q("SELECT * FROM eval_runs WHERE user_id=? ORDER BY id DESC LIMIT 20", (u["id"],))
    for r in runs:
        s = run_summary(r["id"], u)
        r["match"], r["partial"], r["miss"], r["accuracy"] = s["match"], s["partial"], s["miss"], s["accuracy"]
    return runs


@app.get("/api/eval/runs/{rid}")
def eval_run(rid: int, u=Depends(current_user)):
    return run_summary(rid, u)


# ------------------------------------------------------------ dashboard
@app.get("/api/dashboard")
def dashboard(u=Depends(current_user)):
    uid = u["id"]
    one = lambda s: db.q(s, (uid,), one=True)
    t = one("SELECT COUNT(*) n FROM diagnoses WHERE user_id=? AND run_id IS NULL")["n"]
    rv = {r["verdict"]: r["n"] for r in db.q("SELECT verdict, COUNT(*) n FROM reviews WHERE user_id=? GROUP BY verdict", (uid,))}
    flagged = one("SELECT COUNT(*) n FROM diagnoses WHERE user_id=? AND flags != '[]'")["n"]
    last = db.q("SELECT id FROM eval_runs WHERE user_id=? AND status='done' ORDER BY id DESC LIMIT 1", (uid,), one=True)
    ev = run_summary(last["id"], u) if last else None
    lib = db.q("SELECT concept, COUNT(*) n FROM cases GROUP BY concept ORDER BY n DESC")
    layers = db.q("SELECT osi_layer, COUNT(*) n FROM cases GROUP BY osi_layer ORDER BY osi_layer")
    reviewed = sum(rv.values())
    return {"cases": len(db.q("SELECT 1 FROM cases")), "diagnoses": t, "reviewed": reviewed, "reviews": rv, "flagged": flagged,
            "agreement": rv.get("accepted", 0) / reviewed if reviewed else None, "last_eval": ev and {k: ev[k] for k in ("n", "match", "partial", "miss", "accuracy")},
            "library": lib, "layers": layers}


@app.get("/api/failures")
def failures(u=Depends(current_user)):
    """Recorded development-time failures (transcribed, not live). Used for the Responsible AI log."""
    with open(os.path.join(SEED, "ai_responses.json"), encoding="utf-8") as f:
        ai = {r["case_id"]: r for r in json.load(f)["responses"]}
    out = []
    with open(os.path.join(SEED, "human_review.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["verdict"] != "Accepted":
                a = ai.get(r["case_id"], {})
                out.append({"case_id": r["case_id"], "concept": r["concept_tag"], "verdict": r["verdict"], "confidence": a.get("confidence"), "ai_said": a.get("root_cause"),
                            "actually": r["expected_fault"], "note": r["reviewer_note"], "no_evidence": not a.get("evidence")})
    return out


@app.exception_handler(Exception)
async def unhandled(_: Request, exc: Exception):
    return JSONResponse({"detail": "Internal error"}, status_code=500)


app.mount("/", StaticFiles(directory=os.path.join(ROOT, "static"), html=True), name="static")
