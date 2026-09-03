"""
build_dashboard.py -- render the public dashboard to docs/index.html.

Zero dependencies, zero build step, no CDN: one self-contained HTML file that
GitHub Pages serves as-is and that also opens by double-clicking.

Colour decisions (validated, not eyeballed)
-------------------------------------------
* Magnitude charts (concept, OSI layer, severity, confidence) are SINGLE-SERIES.
  Colour encodes nothing there, so they use one blue. Bar length carries the value.
* The verdict chart uses the fixed status palette. Under deuteranopia the
  Accepted-green and Rejected-red sit at Delta E 4.1 -- indistinguishable -- so
  verdict identity is ALWAYS carried by an icon plus a text label, never by
  colour. Colour is redundant reinforcement only.
* Verdict/severity chips put the label in normal ink next to a coloured dot,
  rather than white-on-colour, which keeps text contrast well above 4.5:1.
* A full table view of every case is present, which is also the relief for the
  two status colours that sit under 3:1 on the light surface.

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

AUTHOR = "Muskan Sondhiya"
GITHUB_USER = "Muskan136"
GITHUB_REPO = "https://github.com/Muskan136/netsage-ai"
LINKEDIN = "https://www.linkedin.com/in/muskan-sondhiya-2924a527a/"

# Fixed status palette (never themed). Identity always also carried by icon+label.
STATUS = {
    "Accepted": ("#0ca30c", "&#10003;"),   # check
    "Edited":   ("#fab219", "&#9998;"),    # pencil
    "Rejected": ("#d03b3b", "&#10007;"),   # cross
}
SEVERITY = {
    "Critical": ("#d03b3b", "&#9679;"),
    "High":     ("#ec835a", "&#9679;"),
    "Medium":   ("#fab219", "&#9679;"),
    "Low":      ("#0ca30c", "&#9679;"),
}
SEVERITY_ORDER = ["Critical", "High", "Medium", "Low"]


def read_csv(name):
    with open(os.path.join(DATA, name), encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def esc(v):
    return html.escape(str(v))


def bars(counter, order=None, colours=None, unit="cases"):
    """Single-series horizontal bars. Every row is direct-labelled with its value,
    so the chart is readable with colour removed entirely."""
    if not counter:
        return ""
    items = [(k, counter[k]) for k in order if k in counter] if order else counter.most_common()
    top = max(v for _, v in items)
    rows = []
    for label, value in items:
        pct = value / top * 100
        colour = (colours or {}).get(label, "var(--series-1)")
        rows.append(
            '<div class="bar-row" title="' + esc(label) + ": " + str(value) + " " + unit + '">'
            '<span class="bar-label">' + esc(label) + "</span>"
            '<span class="bar-track"><span class="bar-fill" style="width:' + str(round(pct, 1)) +
            "%;background:" + colour + '"></span></span>'
            '<span class="bar-value">' + str(value) + "</span></div>"
        )
    return "\n".join(rows)


def chip(kind, value):
    table = STATUS if kind == "verdict" else SEVERITY
    colour, icon = table.get(value, ("var(--muted)", "&#9679;"))
    return ('<span class="chip"><span class="chip-icon" style="color:' + colour +
            '" aria-hidden="true">' + icon + "</span>" + esc(value) + "</span>")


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
    agreement = round(accepted / total * 100) if total else 0

    concepts = Counter(c["concept_tag"] for c in cases)
    layers = Counter(c["osi_layer"] for c in cases)
    severities = Counter(c["severity"] for c in cases)
    confidence = Counter(r["ai_confidence"] for r in review)
    trouble = Counter(r["concept_tag"] for r in review if r["verdict"] != "Accepted")

    # confidence x verdict
    matrix = {}
    for r in review:
        matrix.setdefault(r["ai_confidence"], Counter())[r["verdict"]] += 1
    vnames = ["Accepted", "Edited", "Rejected"]
    mrows = []
    for conf in ["high", "medium", "low"]:
        row = matrix.get(conf, Counter())
        cells = "".join('<td class="num">' + str(row.get(v, 0)) + "</td>" for v in vnames)
        n = sum(row.values())
        mrows.append("<tr><th>" + conf + "</th>" + cells +
                     '<td class="num muted">' + str(n) + "</td></tr>")

    # responsible-AI cards
    cards = []
    for r in review:
        if r["verdict"] == "Accepted":
            continue
        resp = ai[r["case_id"]]
        flag = ('<p class="flag"><span aria-hidden="true">&#9888;</span> '
                "The model cited no evidence at all for this diagnosis.</p>"
                if not resp["evidence"] else "")
        cards.append(
            '<article class="rai-card">'
            '<header><h3><code>' + esc(r["case_id"]) + "</code> " +
            esc(r["concept_tag"]) + "</h3>" + chip("verdict", r["verdict"]) + "</header>"
            '<dl><dt>AI said <span class="conf">' + esc(r["ai_confidence"]) +
            " confidence</span></dt><dd>" + esc(resp["root_cause"]) + "</dd>"
            "<dt>Actually was</dt><dd>" + esc(r["expected_fault"]) + "</dd>"
            "<dt>Reviewer</dt><dd>" + esc(r["reviewer_note"]) + "</dd></dl>" + flag +
            "</article>"
        )

    # case table
    trows = []
    for r in review:
        c = by_case[r["case_id"]]
        blob = " ".join([r["case_id"], c["concept_tag"], c["osi_layer"], c["severity"],
                         c["symptom"], c["expected_fault"], r["verdict"]]).lower()
        trows.append(
            '<tr data-search="' + esc(blob) + '">'
            "<td><code>" + esc(r["case_id"]) + "</code></td>"
            "<td>" + esc(c["concept_tag"]) + "</td>"
            '<td class="nowrap">' + esc(c["osi_layer"]) + "</td>"
            "<td>" + chip("severity", c["severity"]) + "</td>"
            '<td class="sym">' + esc(c["symptom"]) + "</td>"
            '<td class="sym">' + esc(c["expected_fault"]) + "</td>"
            '<td class="nowrap">' + esc(r["ai_confidence"]) + "</td>"
            "<td>" + chip("verdict", r["verdict"]) + "</td></tr>"
        )

    doc = TEMPLATE
    for token, value in [
        ("__TOTAL__", str(total)),
        ("__AGREEMENT__", str(agreement)),
        ("__ACCEPTED__", str(accepted)),
        ("__EDITED__", str(verdicts.get("Edited", 0))),
        ("__REJECTED__", str(verdicts.get("Rejected", 0))),
        ("__CORRECTED__", str(corrected)),
        ("__CONCEPT_N__", str(len(concepts))),
        ("__RULES_N__", "10"),
        ("__CONCEPTS__", bars(concepts)),
        ("__LAYERS__", bars(layers)),
        ("__SEVERITIES__", bars(severities, order=SEVERITY_ORDER)),
        ("__CONFIDENCE__", bars(confidence, order=["high", "medium", "low"])),
        ("__TROUBLE__", bars(trouble)),
        ("__VERDICTS__", bars(verdicts, order=vnames,
                              colours={k: v[0] for k, v in STATUS.items()})),
        ("__MATRIX__", "\n".join(mrows)),
        ("__CARDS__", "\n".join(cards)),
        ("__ROWS__", "\n".join(trows)),
        ("__MODEL__", esc(payload.get("model", "unknown"))),
        ("__GENERATED__", datetime.now().strftime("%d %B %Y")),
        ("__AUTHOR__", esc(AUTHOR)),
        ("__GITHUB__", GITHUB_REPO),
        ("__GITHUB_USER__", esc(GITHUB_USER)),
        ("__LINKEDIN__", LINKEDIN),
    ]:
        doc = doc.replace(token, value)

    os.makedirs(DOCS, exist_ok=True)
    out = os.path.join(DOCS, "index.html")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(doc)
    print("Wrote dashboard -> " + out)
    print("Cases " + str(total) + " | agreement " + str(agreement) +
          "% | corrected " + str(corrected) + " | concepts " + str(len(concepts)))


TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>NetSage AI — AI Network Troubleshooting with Human Review</title>
<meta name="description" content="An AI-assisted troubleshooter for Cisco lab networks where every diagnosis is reviewed by a human. 32 cases, 10 deterministic checks, and a documented log of every time the AI was wrong.">
<style>
  :root {
    color-scheme: light;
    --page:        #f9f9f7;
    --surface:     #fcfcfb;
    --surface-2:   #f2f2ee;
    --ink:         #0b0b0b;
    --ink-2:       #52514e;
    --muted:       #898781;
    --line:        #e1e0d9;
    --rule:        #c3c2b7;
    --series-1:    #2a78d6;
    --accent-soft: #eaf2fd;
    --shadow: 0 1px 2px rgba(11,11,11,.05), 0 8px 24px -12px rgba(11,11,11,.14);
  }
  @media (prefers-color-scheme: dark) {
    :root:not([data-theme="light"]) {
      color-scheme: dark;
      --page:        #0d0d0d;
      --surface:     #1a1a19;
      --surface-2:   #232322;
      --ink:         #ffffff;
      --ink-2:       #c3c2b7;
      --muted:       #898781;
      --line:        #2c2c2a;
      --rule:        #383835;
      --series-1:    #3987e5;
      --accent-soft: #16283d;
      --shadow: 0 1px 2px rgba(0,0,0,.4), 0 8px 24px -12px rgba(0,0,0,.6);
    }
  }
  * { box-sizing: border-box; }
  html { scroll-behavior: smooth; }
  body {
    margin: 0; background: var(--page); color: var(--ink);
    font: 15px/1.6 ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", sans-serif;
    -webkit-font-smoothing: antialiased;
  }
  .wrap { max-width: 1140px; margin: 0 auto; padding: 0 22px; }
  a { color: var(--series-1); }

  /* ---------- hero ---------- */
  .hero { padding: 56px 0 40px; border-bottom: 1px solid var(--line); }
  .eyebrow {
    display: inline-flex; align-items: center; gap: 8px; font-size: 12px;
    letter-spacing: .09em; text-transform: uppercase; font-weight: 650;
    color: var(--series-1); background: var(--accent-soft);
    padding: 6px 12px; border-radius: 999px; margin-bottom: 18px;
  }
  h1 { margin: 0 0 10px; font-size: clamp(34px, 6vw, 52px); line-height: 1.05;
       letter-spacing: -0.035em; font-weight: 700; }
  .tagline { margin: 0 0 8px; font-size: clamp(17px, 2.3vw, 21px); color: var(--ink-2);
             max-width: 60ch; line-height: 1.45; }
  .sub { margin: 0; color: var(--muted); max-width: 62ch; }
  .hero-links { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 26px; }
  .btn {
    display: inline-flex; align-items: center; gap: 8px; text-decoration: none;
    font-size: 14px; font-weight: 600; padding: 9px 16px; border-radius: 8px;
    border: 1px solid var(--rule); color: var(--ink); background: var(--surface);
    transition: border-color .15s, transform .15s;
  }
  .btn:hover { border-color: var(--series-1); transform: translateY(-1px); }
  .btn.primary { background: var(--series-1); border-color: var(--series-1); color: #fff; }
  .btn.primary:hover { filter: brightness(1.08); }

  /* ---------- kpi ---------- */
  .kpis { display: grid; gap: 14px; margin: 36px 0 8px;
          grid-template-columns: repeat(auto-fit, minmax(168px, 1fr)); }
  .kpi { background: var(--surface); border: 1px solid var(--line); border-radius: 12px;
         padding: 18px; box-shadow: var(--shadow); }
  .kpi .l { color: var(--muted); font-size: 11.5px; text-transform: uppercase;
            letter-spacing: .07em; font-weight: 650; }
  .kpi .v { font-size: 36px; font-weight: 680; letter-spacing: -0.035em;
            line-height: 1.1; margin: 6px 0 2px; font-variant-numeric: tabular-nums; }
  .kpi .h { color: var(--muted); font-size: 12.5px; }
  .kpi.hl { background: linear-gradient(180deg, var(--accent-soft), var(--surface)); }

  /* ---------- sections ---------- */
  section { padding: 46px 0; border-bottom: 1px solid var(--line); }
  section:last-of-type { border-bottom: 0; }
  h2 { font-size: clamp(21px, 3vw, 27px); margin: 0 0 6px; letter-spacing: -0.02em; }
  .lede { color: var(--ink-2); margin: 0 0 26px; max-width: 68ch; }
  h3.panel-title { margin: 0 0 16px; font-size: 12px; color: var(--muted);
                   text-transform: uppercase; letter-spacing: .07em; font-weight: 650; }
  .grid { display: grid; gap: 16px; grid-template-columns: repeat(auto-fit, minmax(310px, 1fr)); }
  .panel { background: var(--surface); border: 1px solid var(--line);
           border-radius: 12px; padding: 20px; box-shadow: var(--shadow); }

  /* ---------- bars ---------- */
  .bar-row { display: grid; grid-template-columns: 128px 1fr 30px; gap: 12px;
             align-items: center; margin-bottom: 8px; font-size: 13px; }
  .bar-row:last-child { margin-bottom: 0; }
  .bar-label { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--ink-2); }
  .bar-track { background: var(--surface-2); border-radius: 4px; height: 15px; overflow: hidden; }
  .bar-fill { display: block; height: 100%; border-radius: 0 4px 4px 0; transition: width .5s ease; }
  .bar-value { text-align: right; color: var(--ink-2); font-variant-numeric: tabular-nums;
               font-weight: 600; }

  /* ---------- pipeline diagram ---------- */
  .pipe { width: 100%; height: auto; display: block; }
  .pipe text { font-family: inherit; }

  /* ---------- chips ---------- */
  .chip { display: inline-flex; align-items: center; gap: 6px; white-space: nowrap;
          background: var(--surface-2); border: 1px solid var(--line);
          border-radius: 999px; padding: 3px 10px 3px 8px; font-size: 12.5px;
          font-weight: 600; color: var(--ink); }
  .chip-icon { font-size: 12px; line-height: 1; }

  /* ---------- tables ---------- */
  .scroll { overflow-x: auto; }
  table { border-collapse: collapse; width: 100%; font-size: 13.5px; }
  th, td { text-align: left; padding: 10px 12px; border-bottom: 1px solid var(--line);
           vertical-align: top; }
  thead th { color: var(--muted); font-weight: 650; white-space: nowrap;
             font-size: 12px; text-transform: uppercase; letter-spacing: .05em;
             position: sticky; top: 0; background: var(--surface); }
  tbody tr:hover { background: var(--surface-2); }
  td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; }
  td.nowrap { white-space: nowrap; }
  td.sym { min-width: 210px; color: var(--ink-2); }
  .muted { color: var(--muted); }
  code { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 12.5px; }

  /* ---------- responsible AI cards ---------- */
  .rai-grid { display: grid; gap: 14px; grid-template-columns: repeat(auto-fit, minmax(340px, 1fr)); }
  .rai-card { background: var(--surface); border: 1px solid var(--line);
              border-left: 3px solid var(--rule); border-radius: 12px; padding: 18px;
              box-shadow: var(--shadow); }
  .rai-card header { display: flex; justify-content: space-between; align-items: center;
                     gap: 12px; margin-bottom: 12px; }
  .rai-card h3 { margin: 0; font-size: 15px; font-weight: 650; }
  .rai-card dl { margin: 0; }
  .rai-card dt { font-size: 11.5px; text-transform: uppercase; letter-spacing: .06em;
                 color: var(--muted); font-weight: 650; margin-top: 12px; }
  .rai-card dt:first-child { margin-top: 0; }
  .rai-card dd { margin: 4px 0 0; color: var(--ink-2); font-size: 13.5px; line-height: 1.5; }
  .conf { color: var(--muted); font-weight: 500; text-transform: none; letter-spacing: 0; }
  .flag { margin: 12px 0 0; font-size: 13px; font-weight: 600; color: #d03b3b; }

  /* ---------- search ---------- */
  .toolbar { display: flex; gap: 12px; align-items: center; margin-bottom: 14px; flex-wrap: wrap; }
  input[type=search] {
    flex: 1 1 260px; min-width: 200px; font: inherit; font-size: 14px;
    padding: 9px 13px; border-radius: 8px; border: 1px solid var(--rule);
    background: var(--surface); color: var(--ink);
  }
  input[type=search]:focus { outline: 2px solid var(--series-1); outline-offset: -1px; border-color: transparent; }
  .count { color: var(--muted); font-size: 13px; font-variant-numeric: tabular-nums; }

  /* ---------- rules list ---------- */
  .rules { display: grid; gap: 10px; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
           list-style: none; padding: 0; margin: 0; }
  .rules li { background: var(--surface); border: 1px solid var(--line); border-radius: 9px;
              padding: 12px 14px; font-size: 13.5px; color: var(--ink-2); }
  .rules b { color: var(--ink); font-family: ui-monospace, monospace; font-size: 12.5px; }
  ol.safety { margin: 0; padding-left: 22px; }
  ol.safety li { margin-bottom: 9px; color: var(--ink-2); }
  ol.safety b { color: var(--ink); }

  /* ---------- footer ---------- */
  footer { padding: 40px 0 64px; }
  .author { display: flex; flex-wrap: wrap; align-items: center; gap: 18px;
            background: var(--surface); border: 1px solid var(--line);
            border-radius: 12px; padding: 22px; box-shadow: var(--shadow); }
  .avatar { width: 52px; height: 52px; border-radius: 50%; flex: none;
            background: var(--series-1); color: #fff; display: grid; place-items: center;
            font-weight: 700; font-size: 19px; letter-spacing: -0.02em; }
  .author-name { font-weight: 650; font-size: 16px; }
  .author-role { color: var(--muted); font-size: 13.5px; }
  .author-links { margin-left: auto; display: flex; gap: 10px; flex-wrap: wrap; }
  .colophon { color: var(--muted); font-size: 12.5px; margin-top: 22px; line-height: 1.7; }
  .sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
</style>
</head>
<body>

<header class="hero">
  <div class="wrap">
    <span class="eyebrow">AICTE &times; Cisco Virtual Internship 2026 &middot; AI Domain</span>
    <h1>NetSage AI</h1>
    <p class="tagline">An AI troubleshooting assistant for Cisco lab networks — where a human
      reviews every single diagnosis before it counts.</p>
    <p class="sub">It reads a symptom and real <code>show</code>-command output, then proposes a
      root cause, the OSI layer, the next command to run and an evidence-backed fix. It has no
      write path to any device. A person approves, edits, or rejects every answer.</p>
    <nav class="hero-links">
      <a class="btn primary" href="#responsible">See where the AI got it wrong &rarr;</a>
      <a class="btn" href="__GITHUB__">Source on GitHub</a>
      <a class="btn" href="#cases">Browse all 32 cases</a>
    </nav>

    <div class="kpis">
      <div class="kpi hl"><div class="l">Lab cases</div><div class="v">__TOTAL__</div>
        <div class="h">across __CONCEPT_N__ fault types</div></div>
      <div class="kpi"><div class="l">AI agreement</div><div class="v">__AGREEMENT__%</div>
        <div class="h">accepted with no edit</div></div>
      <div class="kpi"><div class="l">Human corrections</div><div class="v">__CORRECTED__</div>
        <div class="h">__EDITED__ edited &middot; __REJECTED__ rejected</div></div>
      <div class="kpi"><div class="l">Deterministic rules</div><div class="v">__RULES_N__</div>
        <div class="h">run with no AI involved</div></div>
      <div class="kpi"><div class="l">Auto-applied fixes</div><div class="v">0</div>
        <div class="h">by design, always</div></div>
    </div>
  </div>
</header>

<main class="wrap">

<!-- ============================= PIPELINE ============================= -->
<section id="how">
  <h2>How it works</h2>
  <p class="lede">Deterministic checks run first and outrank the model. The AI proposes; it never
    disposes. Nothing reaches a device without a person approving it.</p>
  <div class="panel">
    <svg class="pipe" viewBox="0 0 980 210" role="img"
         aria-label="Pipeline: a lab case flows into a deterministic rule checker, then into NetSage AI, then into mandatory human review, then to the dashboard. The human review step is the only path to applying a fix.">
      <defs>
        <marker id="ar" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">
          <path d="M0,0 L10,5 L0,10 z" fill="var(--rule)"/>
        </marker>
      </defs>
      <g font-size="12.5" fill="var(--ink)">
        <!-- 1 -->
        <rect x="4" y="52" width="168" height="76" rx="10" fill="var(--surface-2)" stroke="var(--line)"/>
        <text x="88" y="80" text-anchor="middle" font-weight="650">Lab case</text>
        <text x="88" y="99" text-anchor="middle" font-size="11.5" fill="var(--ink-2)">symptom +</text>
        <text x="88" y="114" text-anchor="middle" font-size="11.5" fill="var(--ink-2)">show output</text>
        <line x1="176" y1="90" x2="204" y2="90" stroke="var(--rule)" stroke-width="1.5" marker-end="url(#ar)"/>
        <!-- 2 -->
        <rect x="208" y="42" width="176" height="96" rx="10" fill="var(--surface-2)" stroke="var(--series-1)" stroke-width="1.5"/>
        <text x="296" y="70" text-anchor="middle" font-weight="650">Rule checker</text>
        <text x="296" y="89" text-anchor="middle" font-size="11.5" fill="var(--ink-2)">10 deterministic rules</text>
        <text x="296" y="105" text-anchor="middle" font-size="11.5" fill="var(--ink-2)">no AI involved</text>
        <text x="296" y="123" text-anchor="middle" font-size="11" fill="var(--series-1)" font-weight="650">facts</text>
        <line x1="388" y1="90" x2="416" y2="90" stroke="var(--rule)" stroke-width="1.5" marker-end="url(#ar)"/>
        <!-- 3 -->
        <rect x="420" y="42" width="176" height="96" rx="10" fill="var(--surface-2)" stroke="var(--line)"/>
        <text x="508" y="70" text-anchor="middle" font-weight="650">NetSage AI</text>
        <text x="508" y="89" text-anchor="middle" font-size="11.5" fill="var(--ink-2)">root cause, confidence,</text>
        <text x="508" y="105" text-anchor="middle" font-size="11.5" fill="var(--ink-2)">quoted evidence, fix</text>
        <text x="508" y="123" text-anchor="middle" font-size="11" fill="var(--muted)" font-weight="650">opinions</text>
        <line x1="600" y1="90" x2="628" y2="90" stroke="var(--rule)" stroke-width="1.5" marker-end="url(#ar)"/>
        <!-- 4 -->
        <rect x="632" y="34" width="180" height="112" rx="10" fill="var(--accent-soft)" stroke="var(--series-1)" stroke-width="2"/>
        <text x="722" y="62" text-anchor="middle" font-weight="700">Human review</text>
        <text x="722" y="82" text-anchor="middle" font-size="11.5" fill="var(--ink-2)">Accepted / Edited /</text>
        <text x="722" y="98" text-anchor="middle" font-size="11.5" fill="var(--ink-2)">Rejected</text>
        <text x="722" y="120" text-anchor="middle" font-size="11" fill="var(--series-1)" font-weight="700">MANDATORY</text>
        <text x="722" y="136" text-anchor="middle" font-size="10.5" fill="var(--muted)">the only path to a fix</text>
        <line x1="816" y1="90" x2="844" y2="90" stroke="var(--rule)" stroke-width="1.5" marker-end="url(#ar)"/>
        <!-- 5 -->
        <rect x="848" y="52" width="128" height="76" rx="10" fill="var(--surface-2)" stroke="var(--line)"/>
        <text x="912" y="80" text-anchor="middle" font-weight="650">Dashboard</text>
        <text x="912" y="99" text-anchor="middle" font-size="11.5" fill="var(--ink-2)">+ Responsible</text>
        <text x="912" y="114" text-anchor="middle" font-size="11.5" fill="var(--ink-2)">AI log</text>
      </g>
      <g font-size="11" fill="var(--muted)">
        <text x="296" y="168" text-anchor="middle">a fact beats an opinion —</text>
        <text x="296" y="183" text-anchor="middle">the checker wins any disagreement</text>
        <text x="722" y="176" text-anchor="middle">the AI never writes to a device</text>
      </g>
    </svg>
  </div>
</section>

<!-- ============================= THEMES ============================= -->
<section id="themes">
  <h2>What the case library covers</h2>
  <p class="lede">32 cases spanning VLAN, gateway, DHCP, DNS, routing, ACL, NAT, wireless, STP and
    more — each one carrying real <code>show</code>-command evidence, an expected fault, an OSI
    layer and a severity.</p>
  <div class="grid">
    <div class="panel"><h3 class="panel-title">Cases by concept</h3>__CONCEPTS__</div>
    <div class="panel"><h3 class="panel-title">Cases by OSI layer</h3>__LAYERS__</div>
    <div class="panel"><h3 class="panel-title">Cases by severity</h3>__SEVERITIES__</div>
    <div class="panel"><h3 class="panel-title">Confidence the AI reported</h3>__CONFIDENCE__</div>
  </div>
</section>

<!-- ============================= AGREEMENT ============================= -->
<section id="agreement">
  <h2>AI versus human</h2>
  <p class="lede">The model matched our expert answer on __ACCEPTED__ of __TOTAL__ cases. The
    interesting number is the other __CORRECTED__.</p>
  <div class="grid">
    <div class="panel">
      <h3 class="panel-title">Human verdict</h3>
      __VERDICTS__
      <p class="colophon" style="margin-top:16px">Every verdict carries an icon and a written
        label. Under red–green colour blindness the accepted-green and rejected-red are almost
        identical, so colour here is reinforcement only — never the signal.</p>
    </div>
    <div class="panel">
      <h3 class="panel-title">Was the AI's confidence honest?</h3>
      <table>
        <thead><tr><th></th><th class="num">Accepted</th><th class="num">Edited</th>
          <th class="num">Rejected</th><th class="num">All</th></tr></thead>
        <tbody>__MATRIX__</tbody>
      </table>
      <p class="colophon" style="margin-top:14px">Corrections clustering in the low and medium rows
        means a reviewer can triage by confidence. Corrections in the <b>high</b> row are the
        dangerous ones — a confident wrong answer.</p>
    </div>
    <div class="panel"><h3 class="panel-title">Concepts needing the most correction</h3>__TROUBLE__</div>
  </div>
</section>

<!-- ============================= RESPONSIBLE AI ============================= -->
<section id="responsible">
  <h2>Where the AI was wrong</h2>
  <p class="lede">This is the most useful part of the project. Every wrong answer below was fluent,
    plausible and confident-sounding. What separated them from the right ones was evidence
    discipline — so the workflow measures that, and a human catches what the measurement misses.</p>
  <div class="rai-grid">__CARDS__</div>
</section>

<!-- ============================= SAFETY ============================= -->
<section id="safety">
  <h2>The safety model</h2>
  <p class="lede">Human review here is a control, not a formality. These rules exist because of
    specific failures in the log above.</p>
  <div class="grid">
    <div class="panel">
      <h3 class="panel-title">Rules enforced on every response</h3>
      <ol class="safety">
        <li><b>Quote or stay quiet.</b> Every claim must cite a line that literally appears in the show output.</li>
        <li><b>Never self-approves.</b> <code>requires_human_review</code> is true on every response.</li>
        <li><b>Fixes are proposals.</b> Config-changing commands appear only inside <code>fix_steps</code>.</li>
        <li><b>No destructive remediation.</b> <code>erase</code>, <code>reload</code> and credential
          changes are forbidden outputs — added after case C26 recommended reloading a router on no evidence.</li>
        <li><b>Empty evidence is auto-flagged</b> regardless of how confident the answer sounds — added after C29.</li>
        <li><b>Facts outrank opinions.</b> Where the rule checker and the model disagree, the checker wins.</li>
      </ol>
    </div>
    <div class="panel">
      <h3 class="panel-title">The 10 deterministic checks</h3>
      <ul class="rules">
        <li><b>R1</b> duplicate IPv4 address</li>
        <li><b>R2</b> host mask vs router mask</li>
        <li><b>R3</b> gateway outside host subnet</li>
        <li><b>R4</b> interface down with host attached</li>
        <li><b>R5</b> missing / wrong access VLAN</li>
        <li><b>R6</b> VLAN absent from trunk</li>
        <li><b>R7</b> subinterface without dot1Q encapsulation</li>
        <li><b>R8</b> missing required route</li>
        <li><b>R9</b> NAT without <code>ip nat inside</code></li>
        <li><b>R10</b> gateway SVI shut down</li>
      </ul>
    </div>
  </div>
</section>

<!-- ============================= CASES ============================= -->
<section id="cases">
  <h2>Full case library</h2>
  <p class="lede">All 32 cases with the expected fault, the AI's confidence and the human verdict.</p>
  <div class="toolbar">
    <input type="search" id="q" placeholder="Search cases — try &quot;NAT&quot;, &quot;rejected&quot;, &quot;VLAN&quot;, &quot;L3&quot;…" aria-label="Search cases">
    <span class="count" id="count"></span>
  </div>
  <div class="panel scroll">
    <table id="cases-table">
      <thead><tr><th>Case</th><th>Concept</th><th>Layer</th><th>Severity</th>
        <th>Symptom</th><th>Expected fault</th><th>AI conf.</th><th>Verdict</th></tr></thead>
      <tbody>__ROWS__</tbody>
    </table>
  </div>
</section>

</main>

<footer class="wrap">
  <div class="author">
    <div class="avatar" aria-hidden="true">MS</div>
    <div>
      <div class="author-name">__AUTHOR__</div>
      <div class="author-role">AICTE × Cisco Virtual Internship 2026 · AI Domain · Project 2</div>
    </div>
    <div class="author-links">
      <a class="btn" href="__LINKEDIN__" rel="noopener">
        <svg width="15" height="15" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M4.98 3.5a2.5 2.5 0 1 1 0 5 2.5 2.5 0 0 1 0-5zM3 9h4v12H3zM9 9h3.8v1.7h.05c.53-1 1.83-2.05 3.77-2.05 4.03 0 4.78 2.65 4.78 6.1V21h-4v-5.35c0-1.28-.02-2.92-1.78-2.92-1.78 0-2.05 1.39-2.05 2.83V21H9z"/></svg>
        LinkedIn</a>
      <a class="btn" href="https://github.com/__GITHUB_USER__" rel="noopener">
        <svg width="15" height="15" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 .5a12 12 0 0 0-3.8 23.4c.6.1.8-.26.8-.57v-2c-3.34.73-4.04-1.6-4.04-1.6-.55-1.4-1.34-1.77-1.34-1.77-1.1-.75.08-.73.08-.73 1.2.08 1.84 1.24 1.84 1.24 1.07 1.84 2.8 1.3 3.49 1 .1-.78.42-1.3.76-1.6-2.67-.3-5.47-1.34-5.47-5.95 0-1.32.47-2.4 1.24-3.24-.12-.3-.54-1.52.12-3.18 0 0 1-.32 3.3 1.24a11.5 11.5 0 0 1 6 0c2.3-1.56 3.3-1.24 3.3-1.24.66 1.66.24 2.88.12 3.18.77.84 1.24 1.92 1.24 3.24 0 4.62-2.8 5.64-5.48 5.94.43.37.81 1.1.81 2.22v3.29c0 .31.2.68.81.57A12 12 0 0 0 12 .5z"/></svg>
        GitHub</a>
      <a class="btn primary" href="__GITHUB__" rel="noopener">View the code</a>
    </div>
  </div>
  <p class="colophon">
    Model <code>__MODEL__</code> · dashboard generated __GENERATED__ ·
    rebuild with <code>python src/build_dashboard.py</code><br>
    The checked-in AI responses are a recorded fixture set so this page and the demo run with no
    API key. The live pipeline (<code>python src/ai_diagnose.py --live</code>) is real; the saved
    responses are its output. Limitations are documented in <code>reports/responsible_ai_log.md</code>.
  </p>
</footer>

<script>
(function () {
  var q = document.getElementById('q'),
      rows = Array.prototype.slice.call(
        document.querySelectorAll('#cases-table tbody tr')),
      count = document.getElementById('count');
  function render() {
    var term = q.value.trim().toLowerCase(), shown = 0;
    rows.forEach(function (r) {
      var hit = !term || r.dataset.search.indexOf(term) !== -1;
      r.hidden = !hit;
      if (hit) shown++;
    });
    count.textContent = shown === rows.length
      ? rows.length + ' cases'
      : shown + ' of ' + rows.length + ' cases';
  }
  q.addEventListener('input', render);
  render();
})();
</script>
</body>
</html>
"""


if __name__ == "__main__":
    build()
