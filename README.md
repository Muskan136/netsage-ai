# NetSage AI: auditable network troubleshooting

NetSage diagnoses Cisco lab faults (CCNA-level) from symptoms and show-command output. The point is not just the diagnosis: **safety is enforced in code**, and a human approves every answer. Full-stack app: FastAPI + SQLite backend, single-page frontend, Docker, tests and CI.

## What makes it different
- **Evidence verification**: every line the model cites is checked against the real show output. Invented lines are flagged "not in output"
- **Destructive-command blocking**: `erase`, `reload`, credential changes and similar are stripped from proposed fixes and reported
- **Forced human review**: `requires_human_review` is always true; accept / edit / reject with notes, exportable as CSV
- **Auto-flags**: no evidence, unverified evidence, blocked commands or low confidence
- **Prompt-injection defence**: symptoms and device output are treated as untrusted data

## Features
- Accounts with per-user history (or one-click guest demo)
- **Diagnose** any of 32 library cases or paste your own symptom and show output
- **Case library** with practice mode (reveal the reference answer after trying yourself)
- **Rule checker**: 10 deterministic checks on a lab inventory JSON (duplicate IPs, mask/gateway mismatches, VLAN and trunk gaps, missing routes, NAT...), no AI involved
- **Live evaluation**: runs the model on library cases, scores each answer against the known fault with a second judge call, and shows a confidence-calibration table
- **Dashboard** with metrics computed only from your real runs and reviews
- **Responsible AI** page with the safety rules and a failure log

## About the numbers
Nothing is pre-filled. Accuracy and agreement figures appear only after you run live evaluations or review diagnoses. The failure log shows examples recorded during development and is labelled as such.

## Run locally
```bash
pip install -r requirements.txt
uvicorn app.main:app --reload      # http://localhost:8000
```
AI features need an Anthropic API key: paste it in the app, or set `ANTHROPIC_API_KEY`. The rule checker and case library work without one.

## Test
```bash
pip install -r requirements-dev.txt && pytest -q
```
Tests use a scripted fake LLM, so they need no network.

## Deploy
Render (Blueprint, `render.yaml` included), or a Docker Space on Hugging Face (port 7860). Mount a disk at `/data` to keep data across deploys.

## Stack
Python · FastAPI · SQLite · Anthropic API · vanilla JS + Chart.js · Docker · pytest · GitHub Actions
