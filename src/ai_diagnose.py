"""
ai_diagnose.py -- run every case in cases.csv through the NetSage diagnosis prompt.

Two modes:

  --offline   (default when no API key is available)
              Replays recorded model responses from data/ai_responses.json so the
              dashboard, the review workflow, and the demo all work on a laptop
              with no network. This is what a grader can run.

  live        Calls the Claude API with the structured prompt in
              prompts/diagnose_prompt.md and writes fresh responses.

Usage
    python src/ai_diagnose.py                 # offline replay, no API key needed
    python src/ai_diagnose.py --live          # real API calls (needs credentials)
    python src/ai_diagnose.py --live --case C07
"""
import argparse
import csv
import json
import os
import sys
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
PROMPTS = os.path.join(ROOT, "prompts")
RESPONSES = os.path.join(DATA, "ai_responses.json")

MODEL = "claude-opus-5"

SYSTEM_PROMPT = """You are NetSage, a Cisco network troubleshooting assistant for a
student lab environment (Cisco Packet Tracer / CCNA-level topologies).

Your job is to reason from SYMPTOMS and SHOW-COMMAND EVIDENCE to a likely root cause.
You are a decision-support tool, not a decision maker.

HARD RULES
1. Never invent output. Only cite lines that literally appear in the evidence block.
   If the evidence is insufficient, say so and lower your confidence.
2. Every claim in root_cause must be traceable to a quoted line in evidence.
3. Never output a configuration-changing command outside fix_steps, and always treat
   fix_steps as requiring human approval.
4. Do not recommend erase, reload, or credential changes.
5. If two causes are equally likely, return the most probable one and list the other
   under alternate_hypotheses.

CONFIDENCE CALIBRATION
- high   : evidence directly shows the misconfiguration.
- medium : evidence strongly implies it but one confirming command is missing.
- low    : the symptom fits several causes and the evidence is thin.
"""

# Enforced server-side so every response is parseable and comparable.
DIAGNOSIS_SCHEMA = {
    "type": "object",
    "properties": {
        "case_id": {"type": "string"},
        "root_cause": {"type": "string"},
        "osi_layer": {"type": "string"},
        "concept_tag": {"type": "string"},
        "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
        "evidence": {"type": "array", "items": {"type": "string"}},
        "next_command": {"type": "string"},
        "fix_steps": {"type": "array", "items": {"type": "string"}},
        "verification": {"type": "string"},
        "alternate_hypotheses": {"type": "array", "items": {"type": "string"}},
        "requires_human_review": {"type": "boolean"},
    },
    "required": ["case_id", "root_cause", "osi_layer", "concept_tag", "confidence",
                 "evidence", "next_command", "fix_steps", "verification",
                 "alternate_hypotheses", "requires_human_review"],
    "additionalProperties": False,
}

USER_TEMPLATE = """CASE_ID: {case_id}
TOPOLOGY NOTE: {topology_note}
SYMPTOM: {symptom}

SHOW-COMMAND EVIDENCE:
---
{show_output}
---

Diagnose this case. Return only the JSON object."""


def load_cases():
    with open(os.path.join(DATA, "cases.csv"), encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def load_show_output(case):
    path = os.path.join(DATA, case["show_output_file"].replace("/", os.sep))
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def diagnose_live(client, case):
    """One structured diagnosis call. Returns the parsed JSON dict."""
    user = USER_TEMPLATE.format(
        case_id=case["case_id"],
        topology_note=case["topology_note"],
        symptom=case["symptom"],
        show_output=load_show_output(case),
    )

    response = client.beta.messages.create(
        model=MODEL,
        max_tokens=16000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        system=SYSTEM_PROMPT,
        thinking={"type": "adaptive"},
        output_config={
            "effort": "high",
            "format": {"type": "json_schema", "schema": DIAGNOSIS_SCHEMA},
        },
        messages=[{"role": "user", "content": user}],
    )

    if response.stop_reason == "refusal":
        raise RuntimeError("Model declined case " + case["case_id"] + ": " +
                           str(getattr(response, "stop_details", None)))

    text = next(b.text for b in response.content if b.type == "text")
    return json.loads(text)


def run_live(case_filter=None):
    try:
        import anthropic
    except ImportError:
        print("The anthropic package is not installed. Run: pip install anthropic")
        return 1

    client = anthropic.Anthropic()
    cases = load_cases()
    if case_filter:
        cases = [c for c in cases if c["case_id"] == case_filter]
        if not cases:
            print("No such case: " + case_filter)
            return 1

    existing = {}
    if os.path.exists(RESPONSES):
        with open(RESPONSES, encoding="utf-8") as fh:
            existing = {r["case_id"]: r for r in json.load(fh)["responses"]}

    for case in cases:
        print("Diagnosing " + case["case_id"] + " ... ", end="", flush=True)
        try:
            result = diagnose_live(client, case)
            result["_generated_at"] = datetime.now(timezone.utc).isoformat()
            result["_model"] = MODEL
            existing[case["case_id"]] = result
            print(result["confidence"] + " confidence")
        except Exception as exc:  # noqa: BLE001 - surface the failure, keep going
            print("FAILED: " + str(exc))

    payload = {"model": MODEL,
               "generated_at": datetime.now(timezone.utc).isoformat(),
               "mode": "live",
               "responses": [existing[k] for k in sorted(existing)]}
    with open(RESPONSES, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)
    print("Wrote " + str(len(payload["responses"])) + " responses -> " + RESPONSES)
    return 0


def run_offline(case_filter=None):
    if not os.path.exists(RESPONSES):
        print("No recorded responses at " + RESPONSES +
              "\nRun with --live once to generate them.")
        return 1
    with open(RESPONSES, encoding="utf-8") as fh:
        payload = json.load(fh)
    rows = payload["responses"]
    if case_filter:
        rows = [r for r in rows if r["case_id"] == case_filter]
    print("Offline replay -- model: " + payload.get("model", "?") +
          ", responses: " + str(len(rows)))
    for r in rows:
        print("")
        print(r["case_id"] + "  [" + r["confidence"] + "]  " + r["concept_tag"] +
              " / " + r["osi_layer"])
        print("  root cause : " + r["root_cause"])
        print("  next cmd   : " + r["next_command"])
        print("  evidence   : " + ("; ".join(r["evidence"]) if r["evidence"] else "(none)"))
    return 0


def main():
    ap = argparse.ArgumentParser(description="Run NetSage AI diagnosis over the case set.")
    ap.add_argument("--live", action="store_true", help="call the Claude API instead of replaying")
    ap.add_argument("--case", help="limit to a single case id, e.g. C07")
    args = ap.parse_args()
    return run_live(args.case) if args.live else run_offline(args.case)


if __name__ == "__main__":
    sys.exit(main())
