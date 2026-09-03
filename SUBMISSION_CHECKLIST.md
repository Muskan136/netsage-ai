# Submission Checklist — AICTE–Cisco Virtual Internship 2026 (AI Domain)

Form: https://forms.gle/zFmd54PwYff8rBDz5

## Deliverables required by the problem statement

| # | Required item | File in this project | Status |
|---|---|---|---|
| 1 | `cases.csv` — all cases with symptom, show outputs, expected fault, OSI layer, concept, severity | `data/cases.csv` (32 rows) + `data/show_outputs/C01–C32.txt` | ✅ |
| 2 | Prompt files — `diagnose_prompt.md` and helper templates | `prompts/diagnose_prompt.md`, `prompts/review_prompt.md` | ✅ |
| 3 | Python checker — rule-based validation script with sample output | `src/rule_checker.py`, sample run in `reports/checker_sample_output.txt` | ✅ |
| 4 | Dashboard — themes and AI agreement rate | `docs/index.html` (static) and `app.py` (interactive) | ✅ |
| 5 | Responsible AI log — 5+ corrected AI responses | `reports/responsible_ai_log.md` (**7** cases) | ✅ |
| 6 | Demo video — 5–10 min: broken case → AI output → review → fix → verification | Script ready at `docs/DEMO_SCRIPT.md` | ⬜ **you record this** |

## Pass conditions from "How Your Work Will Be Checked"

| Check | Pass condition | How this project meets it |
|---|---|---|
| Case coverage | 30+ cases, multiple fault types | 32 cases across 25 concept tags and 8 OSI-layer groupings |
| Evidence use | AI responses quote or reference actual show-command evidence | `evidence` is a required schema field; every case has a real `show_outputs/*.txt`; empty-evidence answers are auto-flagged (see C29) |
| Human oversight | Reviewer log shows accepted, edited and rejected diagnoses | `data/human_review.csv` — 25 Accepted, 5 Edited, 2 Rejected |
| Deterministic checks | Python checker catches basic config errors correctly | 10 rules, 11 findings on the lab inventory, exit code gates on HIGH/CRITICAL |
| Responsible AI | 5+ cases where AI needed correction, documented | 7 cases with root cause, why it failed, and the prompt change it caused |

## Before you submit

- [ ] Fill in your **name and teammate names** in `README.md` (Team table)
- [ ] Deploy the dashboard (README → Deployment, Option A takes ~5 minutes)
- [ ] Paste the live URL at the top of `README.md`
- [ ] Record the demo video using `docs/DEMO_SCRIPT.md`; upload to Drive or unlisted YouTube
- [ ] Zip the project folder: right-click `netsage-ai` → **Send to → Compressed (zipped) folder**
- [ ] Upload to the form: the ZIP, your **course completion certificates**, and the video link
- [ ] Screenshot the final submission confirmation page and keep it

## What to write in the form's project description box

> **NetSage AI** — an AI-assisted troubleshooting helper for Cisco Packet Tracer lab networks
> with mandatory human review. 32 lab cases covering VLAN, gateway, DHCP, DNS, routing
> (static/RIP/OSPF), ACL, NAT, wireless, STP and more, each with real show-command evidence.
> A structured JSON prompt returns root cause, confidence, quoted evidence, next command and
> fix steps; a separate deterministic Python checker validates 10 classes of config error with
> no AI involved and outranks the model on any disagreement. Every diagnosis requires a human
> verdict (Accepted / Edited / Rejected): the AI matched our expert answer on 78% of cases and
> was corrected by a human on 7, including one case where it recommended reloading a router on
> no evidence — which is why the system prompt now forbids destructive remediation.
> Dashboard: [your URL]

## Note on honesty

`data/ai_responses.json` is a **recorded fixture set** so the dashboard and demo run without an
API key — this is stated in the file's own `note` field, in the README, and in the Responsible
AI log's limitations section. If a reviewer asks, say so plainly: the pipeline in
`src/ai_diagnose.py --live` is real and runs against `claude-opus-5`; the checked-in responses
are the saved output so the project is reproducible offline. Don't claim otherwise.
