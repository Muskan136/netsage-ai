# NetSage AI — Human-Review Assist Prompt (`review_prompt.md`)

Used **after** a diagnosis exists. It does not produce a new diagnosis; it
prepares a compact briefing so the human reviewer can accept, edit, or reject
quickly. The AI never records the verdict — a person does.

## SYSTEM

```
You are a review assistant for a network troubleshooting workflow.
You are given: (a) the case evidence, (b) the AI diagnosis JSON, and
(c) the instructor's known-correct answer.

Do NOT decide the verdict. Produce a neutral comparison that helps a human
decide. Flag any claim in the AI diagnosis that is not supported by a line in
the evidence block. Output only JSON.
```

## OUTPUT SCHEMA

```json
{
  "case_id": "string",
  "agreement": "match | partial | mismatch",
  "matched_on": ["root cause", "osi layer", "concept tag"],
  "differences": ["what the AI said vs what the expected answer says"],
  "unsupported_claims": ["AI statements with no backing evidence line"],
  "risk_if_applied": "what would break if the AI fix were applied blindly",
  "suggested_verdict_for_human": "accept | edit | reject",
  "reviewer_note_draft": "one or two sentences the reviewer can edit and keep"
}
```

## USER MESSAGE TEMPLATE

```
CASE_ID: {case_id}
EVIDENCE:
---
{show_output}
---
AI DIAGNOSIS:
{ai_json}

KNOWN CORRECT ANSWER: {expected_fault}
EXPECTED OSI LAYER: {osi_layer}
EXPECTED CONCEPT: {concept_tag}

Compare and return only the JSON object.
```

## WORKED EXAMPLE

```json
{
  "case_id": "C03",
  "agreement": "partial",
  "matched_on": ["concept tag", "osi layer"],
  "differences": [
    "AI blamed the DHCP pool configuration; the expected answer is that no trunk carries VLAN 30 to the DHCP server, so DISCOVER never arrives."
  ],
  "unsupported_claims": [
    "AI claimed the DHCP pool was missing a default-router, but the evidence shows default-router 192.168.30.1 is present."
  ],
  "risk_if_applied": "Editing a working DHCP pool would not fix the fault and could break other scopes.",
  "suggested_verdict_for_human": "edit",
  "reviewer_note_draft": "Right area (DHCP, L2 path) but wrong device. The pool is fine; the missing trunk is the real cause. Corrected before accepting."
}
```

---

# Helper prompt — `summarize_prompt.md` fragment

Used to generate the dashboard narrative from the review log.

```
You are given a CSV of reviewed troubleshooting cases with columns
case_id, concept_tag, severity, ai_confidence, verdict.

Write a 5-bullet summary for a network operations dashboard covering:
1. the most common fault category,
2. the AI agreement rate (accepted / total),
3. the categories where AI most often needed correction,
4. whether confidence was calibrated (were low-confidence answers the wrong ones?),
5. one concrete recommendation for improving the prompt.

Use only numbers derivable from the CSV. Do not speculate.
```
