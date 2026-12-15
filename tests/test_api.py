import json, time
from types import SimpleNamespace as NS

import pytest
from fastapi.testclient import TestClient

from app import main
from app.main import app

client = TestClient(app)
KEY = {"X-API-Key": "k"}
GOOD = {"root_cause": "Access port Fa0/1 is in VLAN 1 instead of VLAN 10.", "osi_layer": "L2", "concept_tag": "VLAN", "confidence": "high",
        "evidence": ["switchport access vlan 1", "this line was invented"], "next_command": "show vlan brief",
        "fix_steps": ["switchport access vlan 10", "reload"], "verification": "ping", "alternate_hypotheses": []}


class FakeClient:
    """Answers both the diagnosis call and the judge call."""
    def __init__(self):
        self.messages = NS(create=self._create)

    def _create(self, **kw):
        is_judge = "grade" in kw["system"]
        text = json.dumps({"verdict": "match", "reason": "same fault"} if is_judge else GOOD)
        return NS(content=[NS(type="text", text="Here you go: " + text)])


@pytest.fixture()
def auth(monkeypatch):
    monkeypatch.setattr(main, "client_for", lambda key: FakeClient())
    return {"Authorization": "Bearer " + client.post("/api/auth/demo").json()["token"]}


def test_requires_auth():
    assert client.get("/api/cases").status_code == 401


def test_case_library_seeded(auth):
    cs = client.get("/api/cases", headers=auth).json()
    assert len(cs) == 32
    assert "show" in client.get(f"/api/cases/{cs[0]['case_id']}", headers=auth).json()["show_output"].lower()


def test_rule_checker_on_sample_and_bad_input(auth):
    inv = client.get("/api/rules/sample", headers=auth).json()
    f = client.post("/api/rules/check", json={"inventory": inv}, headers=auth).json()["findings"]
    assert f and {"rule", "severity", "message", "fix"} <= set(f[0])
    assert client.post("/api/rules/check", json={"inventory": {"hosts": "nope"}}, headers=auth).status_code == 400


def test_diagnose_needs_key(auth):
    assert client.post("/api/diagnose", json={"case_id": "C01"}, headers=auth).status_code == 400


def test_diagnose_flags_invented_evidence_and_blocks_destructive(auth):
    d = client.post("/api/diagnose", json={"case_id": "C01"}, headers={**auth, **KEY}).json()
    ev = {e["text"]: e["found"] for e in d["result"]["evidence_check"]}
    assert ev["this line was invented"] is False
    assert d["result"]["blocked_steps"] == ["reload"] and d["result"]["requires_human_review"] is True
    assert {f["code"] for f in d["flags"]} == {"unverified_evidence", "destructive_fix"}


def test_custom_input_validation(auth):
    assert client.post("/api/diagnose", json={"symptom": "x", "show_output": "y"}, headers={**auth, **KEY}).status_code == 400


def test_review_flow_metrics_and_export(auth):
    d = client.post("/api/diagnose", json={"case_id": "C01"}, headers={**auth, **KEY}).json()
    assert client.post(f"/api/diagnoses/{d['id']}/review", json={"verdict": "edited"}, headers=auth).status_code == 400
    r = client.post(f"/api/diagnoses/{d['id']}/review", json={"verdict": "accepted", "note": "ok"}, headers=auth).json()
    assert r["verdict"] == "accepted"
    dash = client.get("/api/dashboard", headers=auth).json()
    assert dash["diagnoses"] == 1 and dash["reviewed"] == 1 and dash["agreement"] == 1.0 and dash["last_eval"] is None  # nothing is pre-filled
    assert "accepted" in client.get("/api/reviews/export", headers=auth).text


def test_isolation(auth):
    d = client.post("/api/diagnose", json={"case_id": "C01"}, headers={**auth, **KEY}).json()
    other = {"Authorization": "Bearer " + client.post("/api/auth/demo").json()["token"]}
    assert client.get(f"/api/diagnoses/{d['id']}", headers=other).status_code == 404


def test_live_evaluation_run(auth):
    rid = client.post("/api/eval/run", json={"n": 4}, headers={**auth, **KEY}).json()["run_id"]
    for _ in range(50):
        r = client.get(f"/api/eval/runs/{rid}", headers=auth).json()
        if r["run"]["status"] != "running":
            break
        time.sleep(0.1)
    assert r["run"]["status"] == "done" and r["n"] == 4 and r["accuracy"] == 1.0 and r["calibration"]["high"]["match"] == 4


def test_failure_log_is_recorded_examples(auth):
    f = client.get("/api/failures", headers=auth).json()
    assert len(f) == 7 and all(x["ai_said"] and x["actually"] for x in f)
