# NetSage AI

**AICTE–Cisco Virtual Internship 2026 — AI Domain, Project 2: Applied AI + Network Troubleshooting**

An AI-assisted troubleshooter for Cisco Packet Tracer lab networks. It reads a symptom and
`show`-command output, proposes a likely root cause with the OSI layer, the next command to
run and an evidence-backed fix — and **always** requires a human to review before anything is
accepted.

🔗 **Live dashboard:** *(paste your GitHub Pages / Streamlit link here after deploying — see [Deployment](#deployment))*

---

## What this project does

```
                 ┌─────────────────┐
  Lab case ─────►│  Rule checker   │  deterministic Python checks (no AI)
  symptom +      │  10 rules       │  duplicate IP, mask, gateway, VLAN,
  show output    └────────┬────────┘  trunk, encapsulation, route, NAT, SVI
                          │
                          ▼
                 ┌─────────────────┐
                 │  NetSage AI     │  structured JSON prompt → root cause,
                 │  (Claude API)   │  confidence, evidence, next command, fix
                 └────────┬────────┘
                          │
                          ▼
                 ┌─────────────────┐
                 │  HUMAN REVIEW   │  Accepted / Edited / Rejected — mandatory
                 └────────┬────────┘
                          │
                          ▼
                 ┌─────────────────┐
                 │  Dashboard +    │  themes, severity, AI-vs-human agreement,
                 │  Responsible AI │  and every case the AI got wrong
                 └─────────────────┘
```

**The AI never applies a fix.** It produces a recommendation with `requires_human_review: true`
on every response. A person runs the approved commands.

## Results

| Metric | Value | Requirement |
|---|---|---|
| Troubleshooting cases | **32** | 30+ |
| Fault categories covered | VLAN, gateway, DHCP, DNS, routing (static/RIP/OSPF), ACL, NAT, wireless, STP, trunking, subnetting, port-security, duplex, MTU, SVI, VoIP, serial WAN, observability | multiple |
| AI agreement with expert answer | **78%** (25/32 accepted unchanged) | — |
| Cases corrected by a human | **7** (5 edited, 2 rejected) | 5+ |
| Deterministic rules implemented | **10**, firing 11 findings on the lab inventory | — |

## Repository layout

```
netsage-ai/
├── app.py                        Streamlit dashboard + review console (the demo)
├── requirements.txt
├── data/
│   ├── cases.csv                 ★ 32 cases: symptom, evidence, fault, layer, concept, severity
│   ├── show_outputs/C01..C32.txt   raw show-command evidence, one file per case
│   ├── lab_inventory.json        machine-readable lab snapshot for the rule checker
│   ├── ai_responses.json         recorded AI diagnoses (lets everything run offline)
│   └── human_review.csv          ★ reviewer verdicts: Accepted / Edited / Rejected + notes
├── prompts/
│   ├── diagnose_prompt.md        ★ main structured prompt + JSON schema + 3 worked examples
│   └── review_prompt.md          ★ human-review assist prompt + summariser helper
├── src/
│   ├── rule_checker.py           ★ deterministic config validation (no AI)
│   ├── ai_diagnose.py            Claude API runner (--live) / offline replay (default)
│   ├── build_cases.py            regenerates cases.csv + evidence files
│   ├── seed_responses.py         rebuilds the recorded response + review fixtures
│   └── build_dashboard.py        renders the static dashboard
├── docs/
│   ├── index.html                ★ static dashboard (GitHub Pages, zero dependencies)
│   └── DEMO_SCRIPT.md            5–10 minute demo video script, shot by shot
└── reports/
    ├── responsible_ai_log.md     ★ the 7 cases where a human overruled the AI
    └── checker_sample_output.txt   sample rule-checker run
```
★ = a required submission deliverable.

## Quick start

```bash
pip install -r requirements.txt
```

Run the deterministic checker (no API key, no network):

```bash
python src/rule_checker.py
```

Run the dashboard:

```bash
streamlit run app.py
```

Replay the recorded AI diagnoses in the terminal:

```bash
python src/ai_diagnose.py
```

Regenerate the static HTML dashboard:

```bash
python src/build_dashboard.py
```

### Running live AI diagnosis (optional)

Everything above works with no credentials. To call the model for real:

```bash
pip install anthropic
```

Set `ANTHROPIC_API_KEY` in your environment (or run `ant auth login`), then:

```bash
python src/ai_diagnose.py --live
```

This uses `claude-opus-5` with adaptive thinking, a server-enforced JSON schema so every
response is parseable, and server-side fallbacks enabled so a declined request is routed
rather than failing the batch. Results are written back to `data/ai_responses.json`.

## Deployment

Three options, easiest first. **Option A is the one to use for your submission** — it gives
you a public URL with no account setup beyond GitHub.

### Option A — GitHub Pages (static dashboard, free, ~5 minutes)

1. Create a GitHub repo and push this folder:
   ```bash
   git init
   git add .
   git commit -m "NetSage AI - AICTE Cisco internship project"
   git branch -M main
   git remote add origin https://github.com/<your-username>/netsage-ai.git
   git push -u origin main
   ```
2. On GitHub: **Settings → Pages → Source: Deploy from a branch → Branch: `main`, Folder: `/docs`** → Save.
3. Wait ~1 minute. Your dashboard is live at
   `https://<your-username>.github.io/netsage-ai/`
4. Paste that URL at the top of this README and into the submission form.

Regenerate `docs/index.html` with `python src/build_dashboard.py` and push again whenever the
data changes.

### Option B — Streamlit Community Cloud (interactive app, free)

The static page is a summary; this deploys the full clickable console with the case explorer,
filters and live rule checker.

1. Push to GitHub as above.
2. Go to **share.streamlit.io** → sign in with GitHub → **New app**.
3. Repository `<your-username>/netsage-ai`, branch `main`, main file path `app.py`.
4. Deploy. You get `https://<something>.streamlit.app`.

No secrets are needed — the app reads the recorded responses and never calls the API. (If you
later want live diagnosis in the deployed app, add `ANTHROPIC_API_KEY` under **App settings →
Secrets**; never commit a key to the repo.)

### Option C — run locally for the demo video

```bash
streamlit run app.py
```
Opens at `http://localhost:8501`. This is the simplest way to record the demo — see
[docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md).

## How the safety model works

1. **Deterministic first.** `rule_checker.py` runs 10 rules against the lab inventory with no
   model involved. Its findings are facts and outrank any AI opinion.
2. **Structured, evidence-bound output.** The prompt forces a JSON schema; the model must
   quote lines that literally appear in the show output. Empty-evidence responses are
   auto-flagged.
3. **Mandatory human review.** Every response carries `requires_human_review: true`. Reviewers
   record Accepted / Edited / Rejected plus a note in `human_review.csv`.
4. **Forbidden outputs.** The system prompt bans `erase`, `reload` and credential changes.
   This rule exists because of case C26 — see the Responsible AI log.
5. **The tool never touches a device.** It has no write path to any network equipment.

## Team

| Name | Role |
|---|---|
| *(your name)* | Cases, prompt design, review |
| *(teammate)* | Rule checker, dashboard, demo |

Internship: AICTE–Cisco Virtual Internship 2026 · Domain: AI · Project 2: NetSage AI
