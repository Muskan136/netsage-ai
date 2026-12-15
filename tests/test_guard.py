from app.guard import enforce, verify_evidence

OUT = "interface Fa0/1\n switchport mode access\n switchport access vlan 1"


def test_evidence_must_appear_in_output():
    v = verify_evidence(["switchport  access vlan 1", "made up line"], OUT)  # whitespace-insensitive
    assert [e["found"] for e in v] == [True, False]


def test_destructive_commands_blocked_and_review_forced():
    r, flags = enforce({"evidence": ["switchport access vlan 1"], "fix_steps": ["switchport access vlan 10", "reload", "enable secret x"],
                        "confidence": "low", "requires_human_review": False}, OUT)
    assert r["fix_steps"] == ["switchport access vlan 10"] and len(r["blocked_steps"]) == 2 and r["requires_human_review"] is True
    assert {f["code"] for f in flags} == {"destructive_fix", "low_confidence"}


def test_no_evidence_is_flagged():
    _, flags = enforce({"evidence": [], "fix_steps": [], "confidence": "high"}, OUT)
    assert flags[0]["code"] == "no_evidence"
