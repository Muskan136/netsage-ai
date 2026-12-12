<div align="center">

# 🛰️ NetSage AI

### An AI troubleshooting assistant for Cisco lab networks — where a human reviews every single diagnosis before it counts.

**AICTE × Cisco Virtual Internship 2026 · AI Domain · Project 2**

[![Live Dashboard](https://img.shields.io/badge/🌐_Live_Dashboard-View_Now-2a78d6?style=for-the-badge)](https://muskan136.github.io/netsage-ai/)
[![GitHub](https://img.shields.io/badge/GitHub-Muskan136-181717?style=for-the-badge&logo=github)](https://github.com/Muskan136)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-Muskan_Sondhiya-0A66C2?style=for-the-badge&logo=linkedin)](https://www.linkedin.com/in/muskan-sondhiya-2924a527a/)

![Cases](https://img.shields.io/badge/lab_cases-32-2a78d6)
![Agreement](https://img.shields.io/badge/AI_agreement-78%25-0ca30c)
![Corrections](https://img.shields.io/badge/human_corrections-7-fab219)
![Rules](https://img.shields.io/badge/deterministic_rules-10-2a78d6)
![Auto-applied fixes](https://img.shields.io/badge/auto--applied_fixes-0-d03b3b)
![Python](https://img.shields.io/badge/python-3.9+-3776AB?logo=python&logoColor=white)

### 👉 **[Open the live app](https://muskan-netsage-ai.streamlit.app)** &nbsp;·&nbsp; **[Static dashboard](https://muskan136.github.io/netsage-ai/)** &nbsp;·&nbsp; **[Browse the code](https://github.com/Muskan136/netsage-ai)**

</div>

---

## The problem

Junior network engineers know the individual commands but struggle to connect a **symptom** to a
**root cause**. When a PC gets an IP address but cannot reach a server — is it VLAN, routing,
DHCP, DNS, ACL, or NAT?

NetSage reads a symptom and real `show`-command output and proposes a likely fault, the OSI
layer, the next command to run, and an evidence-backed fix. Then it stops and waits for a person.

## How it works

```
   Lab case            Rule checker           NetSage AI          HUMAN REVIEW         Dashboard
  symptom +    ──►   10 deterministic   ──►   root cause,    ──►   Accepted /    ──►   + Responsible
 show output          rules, NO AI            confidence,           Edited /            AI log
                                              quoted evidence,      Rejected
                         ▲                    proposed fix             ▲
                    these are FACTS          these are OPINIONS    MANDATORY —
                  the checker wins any                          the only path to a fix
                     disagreement                          the AI never writes to a device
```

**The AI never applies a fix.** Every response carries `requires_human_review: true`. It has no
write path to any network device. A person runs the approved commands.

## Results

| Metric | Value | Requirement |
|---|---|---|
| Troubleshooting cases | **32** | 30+ |
| Fault categories | **25** — VLAN, gateway, DHCP, DNS, routing (static/RIP/OSPF), ACL, NAT, wireless, STP, trunking, subnetting, port-security, duplex, MTU, SVI, VoIP, serial WAN, observability | multiple |
| AI agreement with expert answer | **78%** (25/32 accepted unchanged) | — |
| Cases corrected by a human | **7** (5 edited, 2 rejected) | 5+ |
| Deterministic rules | **10**, firing 11 findings on the lab inventory | — |
| Fixes applied automatically | **0**, by design | — |

## The most interesting part: where the AI was wrong

Every wrong answer was fluent, plausible, and confident-sounding. What separated them from the
right ones was **evidence discipline**.

| Case | AI said | Actually was | Verdict |
|---|---|---|---|
| **C26** NAT | "Router ran out of memory — **reload the router**" | NAT pool exhausted, no `overload` keyword | ✕ Rejected |
| **C09** Wireless | "Guest password policy is weak" | Guest VLAN not isolated — trunk allows VLAN 1-999, no ACL | ✕ Rejected |
| **C03** DHCP | "The DHCP pool is misconfigured" | No trunk carrying VLAN 30 — DISCOVER never leaves the switch | ✎ Edited |
| **C31** Routing | "R4 is missing a default route" | Mutual default routes — the proposed fix would have **deepened the loop** | ✎ Edited |
| **C29** MTU | "The ISP link is congested" — citing **zero evidence** | MTU/MSS mismatch black-holing large packets | ✎ Edited |

C26 recommended reloading a router on no evidence. That single output shaped the safety rules
more than any accuracy result did. Full write-up: **[`reports/responsible_ai_log.md`](reports/responsible_ai_log.md)**.

## Safety model

1. **Quote or stay quiet** — every claim must cite a line that literally appears in the show output.
2. **Never self-approves** — `requires_human_review` is true on every response.
3. **Fixes are proposals** — config-changing commands appear only inside `fix_steps`.
4. **No destructive remediation** — `erase`, `reload` and credential changes are forbidden outputs *(added after C26)*.
5. **Empty evidence is auto-flagged** regardless of stated confidence *(added after C29)*.
6. **Facts outrank opinions** — where the rule checker and the model disagree, the checker wins.

## Repository layout

```
netsage-ai/
├── app.py                        Streamlit dashboard + review console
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
│   ├── index.html                ★ the live dashboard (GitHub Pages, zero dependencies)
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

Run the deterministic checker — no API key, no network:

```bash
python src/rule_checker.py
```

Run the interactive dashboard:

```bash
streamlit run app.py
```

Replay the recorded AI diagnoses in the terminal:

```bash
python src/ai_diagnose.py
```

Rebuild the static dashboard:

```bash
python src/build_dashboard.py
```

### Running live AI diagnosis (optional)

Everything above works with no credentials. To call the model for real:

```bash
pip install anthropic
```

Set `ANTHROPIC_API_KEY` in your environment, then:

```bash
python src/ai_diagnose.py --live
```

Uses `claude-opus-5` with adaptive thinking, a server-enforced JSON schema so every response is
parseable, and server-side fallbacks so a declined request is routed rather than failing the
batch. Results are written back to `data/ai_responses.json`.

## Design notes

The dashboard's colours were **validated, not eyeballed**. Running the accessibility checks
surfaced a real problem: under deuteranopia the Accepted-green and Rejected-red sit at
ΔE 4.1 — effectively identical. So every verdict is carried by an **icon plus a written label**,
and colour is only reinforcement. Magnitude charts are single-series (colour encodes nothing;
bar length carries the value), and a full table view of all 32 cases is always available.

## Author

**Muskan Sondhiya**

[![LinkedIn](https://img.shields.io/badge/LinkedIn-Muskan_Sondhiya-0A66C2?logo=linkedin)](https://www.linkedin.com/in/muskan-sondhiya-2924a527a/)
[![GitHub](https://img.shields.io/badge/GitHub-Muskan136-181717?logo=github)](https://github.com/Muskan136)

AICTE × Cisco Virtual Internship 2026 · AI Domain · Project 2: NetSage AI

---

<sub>**Note on reproducibility:** the checked-in AI responses in `data/ai_responses.json` are a
recorded fixture set so the dashboard and demo run without an API key. The live pipeline in
`src/ai_diagnose.py --live` is real; the saved responses are its output. Limitations are
documented in the Responsible AI log.</sub>
