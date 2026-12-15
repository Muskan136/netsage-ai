"""Deterministic safety layer applied to every AI diagnosis. Rules are enforced in code, not just in the prompt."""
import re

DESTRUCTIVE = re.compile(
    r"\b(write\s+erase|erase\s+(startup|nvram|flash)|reload|delete\s+(flash|vlan\.dat)|format\s+flash|"
    r"username\s+\S+\s+(password|secret)|enable\s+(secret|password)|no\s+service\s+password-encryption)\b", re.I)


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", str(s).strip().lower())


def verify_evidence(evidence, show_output):
    """'Quote or stay quiet': every cited line must literally appear in the supplied show output."""
    hay = norm(show_output)
    return [{"text": e, "found": bool(norm(e)) and norm(e) in hay} for e in (evidence or [])]


def split_fix_steps(steps):
    ok, blocked = [], []
    for s in steps or []:
        (blocked if DESTRUCTIVE.search(str(s)) else ok).append(str(s))
    return ok, blocked


def enforce(result: dict, show_output: str):
    """Returns (safe_result, flags). Always forces human review and blocks destructive commands."""
    r = dict(result)
    r["evidence_check"] = verify_evidence(r.get("evidence"), show_output)
    r["fix_steps"], r["blocked_steps"] = split_fix_steps(r.get("fix_steps"))
    r["requires_human_review"] = True
    flags = []
    if not r["evidence_check"]:
        flags.append({"code": "no_evidence", "label": "No evidence cited"})
    elif not all(e["found"] for e in r["evidence_check"]):
        n = sum(not e["found"] for e in r["evidence_check"])
        flags.append({"code": "unverified_evidence", "label": f"{n} cited line(s) not found in the show output"})
    if r["blocked_steps"]:
        flags.append({"code": "destructive_fix", "label": f"{len(r['blocked_steps'])} destructive command(s) blocked"})
    if r.get("confidence") == "low":
        flags.append({"code": "low_confidence", "label": "Low confidence"})
    return r, flags
