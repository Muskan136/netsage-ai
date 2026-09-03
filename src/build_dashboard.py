"""
build_dashboard.py -- render a dependency-free static dashboard to docs/index.html.

The Streamlit app (app.py) is the interactive demo. This script produces the
same numbers as a single self-contained HTML file that can be opened by
double-clicking it, or published on GitHub Pages with no build step and no
Python running anywhere.

    python src/build_dashboard.py
"""
import csv
import html
import json
import os
from collections import Counter
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
DOCS = os.path.join(ROOT, "docs")

VERDICT_COLOUR = {"Accepted": "var(--ok)", "Edited": "var(--warn)", "Rejected": "var(--bad)"}


def read_csv(name):
    with open(os.path.join(DATA, name), encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def bar_rows(counter, colour="var(--accent)"):
    """Horizontal bar chart as plain divs -- no chart library, no JS."""
    if not counter:
        return ""
    top = max(counter.values())
    out = []
    for label, value in counter.most_common():
        pct = value / top * 100
        out.append(
            '<div class="bar-row">'
            '<span class="bar-label">' + html.escape(str(label)) + "</span>"
            '<span class="bar-track"><span class="bar-fill" style="width:' +
            str(round(pct, 1)) + "%;background:" + colour + '"></span></span>'
            '<span class="bar-value">' + str(value) + "</span>"
            "</div>"
        )
    return "\n".join(out)


def build():
    cases = read_csv("cases.csv")
    review = read_csv("human_review.csv")
    with open(os.path.join(DATA, "ai_responses.json"), encoding="utf-8") as fh:
        payload = json.load(fh)
    ai = {r["case_id"]: r for r in payload["responses"]}
    by_case = {c["case_id"]: c for c in cases}

    total = len(review)
    verdicts = Counter(r["verdict"] for r in review)
    accepted = verdicts.get("Accepted", 0)
    corrected = total - accepted
    agreement = accepted / total * 100 if total else 0

    concepts = Counter(c["concept_tag"] for c in cases)
    layers = Counter(c["osi_layer"] for c in cases)
    severities = Counter(c["severity"] for c in cases)
    confidence = Counter(r["ai_confidence"] for r in review)
    trouble = Counter(r["concept_tag"] for r in review if r["verdict"] != "Accepted")

    # confidence x verdict matrix
    matrix = {}
    for r in review:
        matrix.setdefault(r["ai_confidence"], Counter())[r["verdict"]] += 1
    verdict_names = ["Accepted", "Edited", "Rejected"]
    matrix_rows = []
    for conf in ["high", "medium", "low"]:
        row = matrix.get(conf, Counter())
        cells = "".join("<td>" + str(row.get(v, 0)) + "</td>" for v in verdict_names)
        matrix_rows.append("<tr><th>" + conf + "</th>" + cells + "</tr>")

    # corrected-case cards
    cards = []
    for r in review:
        if r["verdict"] == "Accepted":
            continue
        resp = ai[r["case_id"]]
        colour = VERDICT_COLOUR.get(r["verdict"], "var(--muted)")
        no_ev = ('<p class="flag">The model cited no evidence at all for this diagnosis.</p>'
                 if not resp["evidence"] else "")
        cards.append(
            '<article class="card">'
            '<header><h3>' + html.escape(r["case_id"]) + " &middot; " +
            html.escape(r["concept_tag"]) + "</h3>"
            '<span class="pill" style="background:' + colour + '">' +
            html.escape(r["verdict"]) + "</span></header>"
            '<p><strong>AI said</strong> (' + html.escape(r["ai_confidence"]) +
            " confidence): " + html.escape(resp["root_cause"]) + "</p>"
            "<p><strong>Actually was:</strong> " + html.escape(r["expected_fault"]) + "</p>"
            '<p class="note"><strong>Reviewer:</strong> ' +
            html.escape(r["reviewer_note"]) + "</p>" + no_ev +
            "</article>"
        )

    # full case table
    trows = []
    for r in review:
        c = by_case[r["case_id"]]
        colour = VERDICT_COLOUR.get(r["verdict"], "var(--muted)")
        trows.append(
            "<tr><td><code>" + html.escape(r["case_id"]) + "</code></td>"
            "<td>" + html.escape(c["concept_tag"]) + "</td>"
            "<td>" + html.escape(c["osi_layer"]) + "</td>"
            "<td>" + html.escape(c["severity"]) + "</td>"
            "<td>" + html.escape(c["symptom"]) + "</td>"
            "<td>" + html.escape(c["expected_fault"]) + "</td>"
            "<td>" + html.escape(r["ai_confidence"]) + "</td>"
            '<td><span class="pill sm" style="background:' + colour + '">' +
            html.escape(r["verdict"]) + "</span></td></tr>"
        )

    generated = datetime.now().strftime("%d %b %Y")

    doc = TEMPLATE.format(
        total=total, agreement=round(agreement),
        accepted=accepted, edited=verdicts.get("Edited", 0),
        rejected=verdicts.get("Rejected", 0), corrected=corrected,
        concepts=bar_rows(concepts),
        layers=bar_rows(layers, "var(--accent2)"),
        severities=bar_rows(severities, "var(--warn)"),
        confidence=bar_rows(confidence, "var(--accent2)"),
        trouble=bar_rows(trouble, "var(--bad)"),
        matrix_rows="\n".join(matrix_rows),
        cards="\n".join(cards),
        rows="\n".join(trows),
        model=html.escape(payload.get("model", "unknown")),
        generated=generated,
    )

    os.makedirs(DOCS, exist_ok=True)
    out = os.path.join(DOCS, "index.html")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(doc)
    print("Wrote dashboard -> " + out)
    print("Cases: " + str(total) + " | agreement: " + str(round(agreement)) +
          "% | corrected by human: " + str(corrected))


TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>NetSage AI — Troubleshooting Dashboard</title>
<style>
  :root {{
    --bg: #f7f7f5; --panel: #ffffff; --ink: #1a1a18; --muted: #6b6b66;
    --line: #e2e2dd; --accent: #2f6f9f; --accent2: #6a5acd;
    --ok: #2e7d32; --warn: #b26a00; --bad: #b3261e;
  }}
  @media (prefers-color-scheme: dark) {{
    :root {{
      --bg: #17171a; --panel: #202024; --ink: #ececea; --muted: #a0a09a;
      --line: #33333a; --accent: #6aa6d6; --accent2: #9d90e8;
      --ok: #6cc070; --warn: #e0a144; --bad: #e2685e;
    }}
  }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; background: var(--bg); color: var(--ink);
    font: 15px/1.55 ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }}
  .wrap {{ max-width: 1120px; margin: 0 auto; padding: 32px 20px 72px; }}
  header.top {{ border-bottom: 1px solid var(--line); padding-bottom: 20px; margin-bottom: 28px; }}
  h1 {{ margin: 0 0 6px; font-size: 30px; letter-spacing: -0.02em; }}
  .sub {{ color: var(--muted); margin: 0; }}
  .kpis {{ display: grid; gap: 14px; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); margin-bottom: 32px; }}
  .kpi {{ background: var(--panel); border: 1px solid var(--line); border-radius: 10px; padding: 16px; }}
  .kpi .v {{ font-size: 30px; font-weight: 650; letter-spacing: -0.02em; }}
  .kpi .l {{ color: var(--muted); font-size: 13px; text-transform: uppercase; letter-spacing: .05em; }}
  .kpi .h {{ color: var(--muted); font-size: 12px; margin-top: 4px; }}
  section {{ margin-bottom: 36px; }}
  h2 {{ font-size: 19px; margin: 0 0 14px; }}
  .grid2 {{ display: grid; gap: 20px; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); }}
  .panel {{ background: var(--panel); border: 1px solid var(--line); border-radius: 10px; padding: 18px; }}
  .panel h3 {{ margin: 0 0 14px; font-size: 15px; color: var(--muted);
    text-transform: uppercase; letter-spacing: .05em; font-weight: 600; }}
  .bar-row {{ display: grid; grid-template-columns: 140px 1fr 34px; gap: 10px;
    align-items: center; margin-bottom: 7px; font-size: 13px; }}
  .bar-label {{ overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
  .bar-track {{ background: var(--line); border-radius: 4px; height: 14px; overflow: hidden; }}
  .bar-fill {{ display: block; height: 100%; border-radius: 4px; }}
  .bar-value {{ text-align: right; color: var(--muted); font-variant-numeric: tabular-nums; }}
  table {{ border-collapse: collapse; width: 100%; font-size: 13px; }}
  th, td {{ text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--line); vertical-align: top; }}
  th {{ color: var(--muted); font-weight: 600; white-space: nowrap; }}
  .scroll {{ overflow-x: auto; }}
  .pill {{ color: #fff; border-radius: 999px; padding: 3px 10px; font-size: 12px; font-weight: 600; }}
  .pill.sm {{ font-size: 11px; padding: 2px 8px; }}
  .card {{ background: var(--panel); border: 1px solid var(--line); border-radius: 10px;
    padding: 16px; margin-bottom: 14px; }}
  .card header {{ display: flex; justify-content: space-between; align-items: center; gap: 12px; margin-bottom: 8px; }}
  .card h3 {{ margin: 0; font-size: 15px; }}
  .card p {{ margin: 6px 0; }}
  .note {{ color: var(--muted); }}
  .flag {{ color: var(--bad); font-weight: 600; }}
  .rules li {{ margin-bottom: 5px; }}
  footer {{ color: var(--muted); font-size: 13px; border-top: 1px solid var(--line); padding-top: 18px; }}
  code {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12.5px; }}
</style>
</head>
<body>
<div class="wrap">

<header class="top">
  <h1>NetSage AI</h1>
  <p class="sub">AI-assisted troubleshooting for Cisco lab networks — every diagnosis reviewed by a human before it counts.</p>
</header>

<div class="kpis">
  <div class="kpi"><div class="l">Cases</div><div class="v">{total}</div><div class="h">requirement: 30+</div></div>
  <div class="kpi"><div class="l">AI agreement</div><div class="v">{agreement}%</div><div class="h">accepted with no edit</div></div>
  <div class="kpi"><div class="l">Edited</div><div class="v">{edited}</div><div class="h">partially correct</div></div>
  <div class="kpi"><div class="l">Rejected</div><div class="v">{rejected}</div><div class="h">wrong or unsafe</div></div>
  <div class="kpi"><div class="l">Human corrections</div><div class="v">{corrected}</div><div class="h">requirement: 5+</div></div>
</div>

<section>
  <h2>Issue themes</h2>
  <div class="grid2">
    <div class="panel"><h3>By concept</h3>{concepts}</div>
    <div class="panel"><h3>By OSI layer</h3>{layers}</div>
    <div class="panel"><h3>By severity</h3>{severities}</div>
    <div class="panel"><h3>AI confidence reported</h3>{confidence}</div>
  </div>
</section>

<section>
  <h2>Was the AI's confidence calibrated?</h2>
  <div class="grid2">
    <div class="panel">
      <h3>Confidence vs human verdict</h3>
      <table>
        <tr><th></th><th>Accepted</th><th>Edited</th><th>Rejected</th></tr>
        {matrix_rows}
      </table>
      <p class="note" style="margin-top:12px">If the corrections cluster in the low and medium
      rows, the confidence signal is useful and reviewers can triage by it. Corrections in the
      <em>high</em> row are the dangerous ones — a confident wrong answer.</p>
    </div>
    <div class="panel"><h3>Concepts needing the most correction</h3>{trouble}</div>
  </div>
</section>

<section>
  <h2>Responsible AI log — where the human overruled the model</h2>
  {cards}
</section>

<section>
  <h2>Safety rules enforced in the prompt</h2>
  <div class="panel">
    <ol class="rules">
      <li>Every claim must quote a line that literally appears in the show output.</li>
      <li><code>requires_human_review</code> is always true — the tool never self-approves.</li>
      <li>Configuration-changing commands appear only under <code>fix_steps</code>.</li>
      <li><code>erase</code>, <code>reload</code>, and credential changes are forbidden outputs.</li>
      <li>Empty-evidence responses are auto-flagged regardless of stated confidence.</li>
      <li>Deterministic rule-checker findings outrank the model: a fact beats an opinion.</li>
    </ol>
  </div>
</section>

<section>
  <h2>Full case library</h2>
  <div class="panel scroll">
    <table>
      <tr><th>Case</th><th>Concept</th><th>Layer</th><th>Severity</th>
          <th>Symptom</th><th>Expected fault</th><th>AI conf.</th><th>Verdict</th></tr>
      {rows}
    </table>
  </div>
</section>

<footer>
  Model: <code>{model}</code> · dashboard generated {generated} ·
  regenerate with <code>python src/build_dashboard.py</code>
</footer>

</div>
</body>
</html>
"""


if __name__ == "__main__":
    build()
