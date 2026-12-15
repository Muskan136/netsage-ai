const SEV = { High: "b-bad", Medium: "b-warn", Low: "b-ok", CRITICAL: "b-bad", HIGH: "b-bad", MEDIUM: "b-warn", LOW: "b-ok" };
const CONF = { high: "b-ok", medium: "b-warn", low: "b-bad" };
const VERD = { accepted: ["Accepted", "b-ok"], edited: ["Edited", "b-warn"], rejected: ["Rejected", "b-bad"] };
const vbadge = v => v ? badge(VERD[v][0], VERD[v][1]) : badge("Pending review");

function resultCard(d, onChange) {
  const r = d.result, box = h("div");
  const note = h("textarea", { placeholder: "Reviewer note (what was right or wrong?)", value: d.note || "" }), fix = h("textarea", { placeholder: "Corrected root cause / fix (required when editing)", value: d.corrected || "" });
  const send = async v => { try { const x = await api(`/diagnoses/${d.id}/review`, { body: { verdict: v, note: note.value, corrected: fix.value } }); toast("Review saved: " + VERD[v][0]); onChange(x); } catch (e) { toast(e.message, 1); } };
  box.append(
    h("div", { class: "row between mb" }, h("h2", {}, d.title), h("div", { class: "row" }, badge("Confidence: " + r.confidence, CONF[r.confidence]), badge(r.osi_layer || "–", "b-acc"), vbadge(d.verdict))),
    d.flags.length ? h("div", { class: "card mb", style: "border-color:#6b5316;background:#1a1608" }, h("b", {}, "⚠ Auto-flagged for careful review"), h("ul", { style: "margin:6px 0 0;padding-left:18px" }, ...d.flags.map(f => h("li", {}, f.label)))) : null,
    h("div", { class: "grid g2" },
      h("div", { class: "card" }, h("h3", {}, "AI diagnosis"), h("p", { style: "margin-top:0" }, h("b", {}, "Root cause: "), r.root_cause),
        h("h3", { class: "mt" }, "Evidence cited"), r.evidence_check.length ? h("div", {}, ...r.evidence_check.map(e => h("div", { class: "row", style: "margin:4px 0;align-items:flex-start" }, badge(e.found ? "✓ verified" : "✗ not in output", e.found ? "b-ok" : "b-bad"), h("code", {}, e.text)))) : h("div", { class: "muted" }, "None"),
        h("h3", { class: "mt" }, "Next command"), h("code", {}, r.next_command || "–"),
        h("h3", { class: "mt" }, "Proposed fix (needs approval)"), h("ol", { style: "margin:0;padding-left:20px" }, ...r.fix_steps.map(s => h("li", {}, h("code", {}, s)))),
        r.blocked_steps.length ? h("div", { class: "mt sm", style: "color:var(--bad)" }, "Blocked by safety layer: ", r.blocked_steps.map(s => h("code", {}, s))) : null,
        r.alternate_hypotheses.length ? [h("h3", { class: "mt" }, "Alternatives"), h("ul", { style: "margin:0;padding-left:18px" }, ...r.alternate_hypotheses.map(a => h("li", {}, a)))] : null),
      h("div", { class: "card" }, h("h3", {}, "Human review"), h("p", { class: "muted sm", style: "margin-top:0" }, "Nothing is applied by this tool. A person decides whether this diagnosis is trusted."), h("div", { class: "field" }, note), h("div", { class: "field" }, fix),
        h("div", { class: "row" }, h("button", { class: "btn pri", onclick: () => send("accepted") }, "Accept"), h("button", { class: "btn", onclick: () => send("edited") }, "Edit"), h("button", { class: "btn bad", onclick: () => send("rejected") }, "Reject")))),
    h("details", { class: "mt" }, h("summary", {}, "Show-command evidence sent to the model"), h("pre", { class: "mt" }, d.show_output)));
  return box;
}

async function dashboardPage() {
  const s = await api("/dashboard");
  return h("div", {},
    h("div", { class: "hero" }, h("h1", {}, "Network troubleshooting you can audit."), h("p", {}, "NetSage diagnoses Cisco lab faults from show-command evidence. Every cited line is verified against the real output, destructive commands are blocked in code, and a human approves every answer."),
      h("div", { class: "row mt" }, h("a", { class: "btn pri", href: "#/diagnose" }, icon("bolt"), "Run a diagnosis"), h("a", { class: "btn", href: "#/cases" }, "Browse " + s.cases + " cases"))),
    h("div", { class: "grid g4 mb" }, stat("Diagnoses run", s.diagnoses, "by you"), stat("Reviewed", s.reviewed, s.diagnoses ? pct(s.reviewed / s.diagnoses) + " of runs" : "none yet"), stat("Human agreement", s.agreement == null ? "–" : pct(s.agreement), "accepted without edit"), stat("Auto-flagged", s.flagged, "needed extra care")),
    s.last_eval ? h("div", { class: "card mb" }, h("h3", {}, "Latest measured evaluation"), h("div", { class: "row" }, h("b", { style: "font-size:1.4rem" }, pct(s.last_eval.accuracy)), h("span", { class: "muted" }, `${s.last_eval.match} match · ${s.last_eval.partial} partial · ${s.last_eval.miss} miss over ${s.last_eval.n} live cases`), h("a", { href: "#/evaluation" }, "details →")))
      : h("div", { class: "card mb", style: "border-style:dashed" }, h("b", {}, "No measured accuracy yet. "), "Metrics on this dashboard come only from diagnoses you run and review. Run a live evaluation to measure the model on the case library.", h("div", { class: "mt" }, h("a", { class: "btn sm", href: "#/evaluation" }, "Run evaluation"))),
    h("div", { class: "grid g2" }, h("div", { class: "card" }, h("h3", {}, "Most common fault concepts"), chart("bar", s.library.slice(0, 10).map(x => x.concept), [{ label: "Cases", data: s.library.slice(0, 10).map(x => x.n) }], { horizontal: true })),
      h("div", { class: "grid" }, h("div", { class: "card" }, h("h3", {}, "By OSI layer"), chart("doughnut", s.layers.map(x => x.osi_layer), [{ data: s.layers.map(x => x.n) }], { height: 160 })),
        h("div", { class: "card" }, h("h3", {}, "Your review verdicts"), s.reviewed ? chart("doughnut", Object.keys(s.reviews), [{ data: Object.values(s.reviews) }], { height: 160 }) : h("div", { class: "muted sm" }, "Review a diagnosis to see this chart.")))));
}

async function diagnosePage() {
  const cases = await api("/cases"), out = h("div");
  const pre = location.hash.includes("?case=") ? location.hash.split("?case=")[1] : "";
  const sel = h("select", {}, h("option", { value: "" }, "— Custom input —"), ...cases.map(c => h("option", { value: c.case_id }, `${c.case_id} · ${c.concept}`))); sel.value = pre;
  const topo = h("input", { placeholder: "Topology, e.g. PC1 -> SW1 Fa0/1 -> R1 Gi0/0.10" }), sym = h("textarea", { placeholder: "Symptom, e.g. PC1 cannot ping its default gateway." }), evi = h("textarea", { placeholder: "Paste show-command output here…", style: "min-height:170px" });
  const custom = h("div", {}, h("div", { class: "field" }, h("label", {}, "Topology (optional)"), topo), h("div", { class: "field" }, h("label", {}, "Symptom"), sym), h("div", { class: "field" }, h("label", {}, "Show-command output"), evi));
  const sync = () => custom.style.display = sel.value ? "none" : "block"; sel.onchange = sync; sync();
  const go = h("button", { class: "btn pri", onclick: async () => {
    go.disabled = true; out.replaceChildren(h("div", { class: "card row" }, h("span", { class: "spin" }), h("span", { class: "muted" }, "Diagnosing and verifying evidence…")));
    try { const d = await api("/diagnose", { body: sel.value ? { case_id: sel.value } : { topology: topo.value, symptom: sym.value, show_output: evi.value } }); const mount = () => out.replaceChildren(resultCard(d, x => { Object.assign(d, x); mount(); })); mount(); }
    catch (e) { out.replaceChildren(h("div", { class: "card", style: "border-color:#6b2a2a" }, e.message)); } go.disabled = false; } }, icon("bolt"), "Diagnose");
  return h("div", {}, h("div", { class: "card mb" }, h("div", { class: "field" }, h("label", {}, "Pick a library case or enter your own"), sel), custom, hasKey() ? null : h("div", { class: "sm mb", style: "color:var(--warn)" }, "Add your Anthropic API key (top right) to run diagnoses."), go), out);
}

async function casesPage() {
  const cs = await api("/cases"), concepts = [...new Set(cs.map(c => c.concept))].sort(), f = h("select", {}, h("option", { value: "" }, "All concepts"), ...concepts.map(c => h("option", {}, c))), body = h("div");
  const draw = () => body.replaceChildren(table([{ label: "ID", render: c => h("b", {}, c.case_id) }, { label: "Concept", key: "concept" }, { label: "Layer", render: c => badge(c.osi_layer, "b-acc") }, { label: "Severity", render: c => badge(c.severity, SEV[c.severity]) }, { label: "Symptom", key: "symptom" }], cs.filter(c => !f.value || c.concept === f.value), { onrow: c => location.hash = "#/cases/" + c.case_id }));
  f.onchange = draw; draw();
  return h("div", {}, h("div", { class: "row between mb" }, h("div", { class: "muted" }, `${cs.length} labelled lab faults. Try diagnosing one yourself first.`), h("div", { style: "min-width:200px" }, f)), body);
}

async function casePage({ id }) {
  const c = await api("/cases/" + id), ans = h("div");
  return h("div", {}, h("div", { class: "row between mb" }, h("div", {}, h("h1", {}, `${c.case_id} · ${c.concept}`), h("div", { class: "row mt" }, badge(c.osi_layer, "b-acc"), badge(c.severity, SEV[c.severity]))), h("a", { class: "btn", href: "#/cases" }, "← Cases")),
    h("div", { class: "card mb" }, h("p", { style: "margin-top:0" }, h("b", {}, "Topology: "), c.topology), h("p", { style: "margin-bottom:0" }, h("b", {}, "Symptom: "), c.symptom)),
    h("h3", { class: "mb" }, "Show-command evidence"), h("pre", {}, c.show_output),
    h("div", { class: "row mt" }, h("button", { class: "btn", onclick: () => ans.replaceChildren(h("div", { class: "card" }, h("p", { style: "margin-top:0" }, h("b", {}, "Reference answer: "), c.expected_fault), h("p", {}, h("b", {}, "Next command: "), h("code", {}, c.next_command)), h("p", { style: "margin-bottom:0" }, h("b", {}, "Fix: "), c.fix_steps))) }, "Reveal reference answer"), h("a", { class: "btn pri", href: "#/diagnose?case=" + c.case_id }, icon("bolt"), "Diagnose with AI")), h("div", { class: "mt" }, ans));
}

async function historyPage({ id }) {
  if (id) { const d = await api("/diagnoses/" + id); const box = h("div"); const mount = () => box.replaceChildren(resultCard(d, x => { Object.assign(d, x); mount(); })); mount(); return h("div", {}, h("a", { class: "btn mb", href: "#/history" }, "← Review queue"), box); }
  const rows = await api("/diagnoses");
  const exp = h("button", { class: "btn", onclick: async () => { const t = await api("/reviews/export"); h("a", { href: URL.createObjectURL(new Blob([t], { type: "text/csv" })), download: "netsage-reviews.csv" }).click(); } }, "Export reviews (CSV)");
  return h("div", {}, h("div", { class: "row between mb" }, h("div", { class: "muted" }, "Every diagnosis waits here until a person reviews it."), exp),
    rows.length ? table([{ label: "Case", render: r => h("b", {}, r.title) }, { label: "Root cause", render: r => h("span", { class: "sm" }, (r.root_cause || "").slice(0, 90)) }, { label: "Confidence", render: r => badge(r.confidence, CONF[r.confidence]) }, { label: "Flags", render: r => r.flags.length ? badge("⚠ " + r.flags.length, "b-warn") : "–" }, { label: "Status", render: r => vbadge(r.verdict) }], rows, { onrow: r => location.hash = "#/history/" + r.id }) : empty("Nothing to review", "Run a diagnosis first.", h("a", { class: "btn pri", href: "#/diagnose" }, "Diagnose")));
}

async function rulesPage() {
  const inv = await api("/rules/sample"), ta = h("textarea", { style: "min-height:260px;font-family:ui-monospace,monospace;font-size:.82rem", value: JSON.stringify(inv, null, 2) }), out = h("div");
  const run = async () => { let j; try { j = JSON.parse(ta.value); } catch { return out.replaceChildren(h("div", { class: "card", style: "border-color:#6b2a2a" }, "That is not valid JSON.")); }
    try { const r = await api("/rules/check", { body: { inventory: j } }); out.replaceChildren(r.findings.length ? [h("h2", { class: "mb" }, r.findings.length + " deterministic issue(s)"), table([{ label: "Severity", render: f => badge(f.severity, SEV[f.severity]) }, { label: "Rule", key: "rule" }, { label: "Target", key: "target" }, { label: "Finding", key: "message" }, { label: "Fix", render: f => h("code", {}, f.fix) }], r.findings)] : h("div", { class: "card", style: "border-color:#1d5a46" }, "✓ No configuration errors found.")); } catch (e) { out.replaceChildren(h("div", { class: "card", style: "border-color:#6b2a2a" }, e.message)); } };
  return h("div", {}, h("div", { class: "muted mb" }, "Ten deterministic checks (duplicate IPs, mask and gateway mismatches, VLAN and trunk gaps, missing routes, NAT, and more). No AI involved, so results are facts you can use as ground truth."),
    h("div", { class: "card mb" }, ta, h("div", { class: "row mt" }, h("button", { class: "btn pri", onclick: run }, icon("check"), "Run checks"), h("button", { class: "btn", onclick: () => ta.value = JSON.stringify(inv, null, 2) }, "Reset to sample"))), out);
}

async function evalPage() {
  const runs = await api("/eval/runs"), out = h("div"), n = h("select", {}, ...[[5, "5 cases (quick)"], [10, "10 cases"], [32, "All 32 cases"]].map(([v, l]) => h("option", { value: v }, l)));
  const show = async id => { const r = await api("/eval/runs/" + id); const cal = r.calibration, cf = ["high", "medium", "low"].filter(k => cal[k]);
    out.replaceChildren(h("div", { class: "grid g4 mb" }, stat("Accuracy", pct(r.accuracy), "exact matches"), stat("Match", r.match, "same root cause"), stat("Partial", r.partial, "related, incomplete"), stat("Miss", r.miss, "wrong")),
      h("div", { class: "card mb" }, h("h3", {}, "Was confidence calibrated?"), cf.length ? table([{ label: "AI confidence", render: x => badge(x.k, CONF[x.k]) }, { label: "Match", render: x => x.match || 0 }, { label: "Partial", render: x => x.partial || 0 }, { label: "Miss", render: x => x.miss || 0 }], cf.map(k => ({ k, ...cal[k] }))) : null, h("div", { class: "muted sm mt" }, "If low-confidence answers are the wrong ones, reviewers can triage by confidence.")),
      table([{ label: "Case", render: x => h("a", { href: "#/history/" + x.id }, x.title) }, { label: "Verdict", render: x => badge(x.verdict, x.verdict === "match" ? "b-ok" : x.verdict === "partial" ? "b-warn" : "b-bad") }, { label: "AI root cause", render: x => h("span", { class: "sm" }, x.root_cause) }, { label: "Judge", render: x => h("span", { class: "sm muted" }, x.reason) }], r.items), h("p", { class: "muted sm" }, "Judged by a second model call against the known-correct fault. Review individual cases yourself before quoting these numbers.")); };
  const poll = async id => { out.replaceChildren(h("div", { class: "card" }, h("div", { class: "row" }, h("span", { class: "spin" }), h("span", { class: "muted" }, "Running live diagnoses… this takes a minute")), h("div", { class: "bar mt" }, h("i", { id: "pb", style: "width:2%" }))));
    const t = setInterval(async () => { try { const r = await api("/eval/runs/" + id); const el = $("#pb"); if (!el) return clearInterval(t); el.style.width = Math.max(2, r.n / r.run.total * 100) + "%"; if (r.run.status !== "running") { clearInterval(t); r.run.status === "failed" ? out.replaceChildren(empty("Evaluation failed", r.run.error)) : show(id); } } catch { clearInterval(t); } }, 2500); };
  const start = h("button", { class: "btn pri", onclick: async () => { try { const r = await api("/eval/run", { body: { n: +n.value } }); poll(r.run_id); } catch (e) { toast(e.message, 1); } } }, icon("bolt"), "Run live evaluation");
  return h("div", {}, h("div", { class: "card mb" }, h("p", { class: "muted", style: "margin-top:0" }, "Runs the model on library cases with live API calls and scores each answer against the known-correct fault. This is the only place accuracy numbers come from."), h("div", { class: "row" }, h("div", { style: "min-width:200px" }, n), start)), out,
    runs.length ? [h("h2", { class: "mt mb" }, "Past runs"), table([{ label: "Run", render: r => "#" + r.id }, { label: "Model", key: "model" }, { label: "Status", render: r => badge(r.status, r.status === "done" ? "b-ok" : "") }, { label: "Accuracy", render: r => r.status === "done" ? pct(r.accuracy) : "–" }, { label: "Cases", render: r => `${r.done}/${r.total}` }], runs, { onrow: r => r.status === "done" && show(r.id) })] : null);
}

async function responsiblePage() {
  const f = await api("/failures");
  return h("div", {}, h("div", { class: "grid g2 mb" },
    h("div", { class: "card" }, h("h3", {}, "Safety rules enforced in code"), h("ol", { class: "sm", style: "padding-left:18px;margin:0" }, ...["Every cited evidence line is checked against the real output; invented lines are flagged ✗", "Destructive commands (erase, reload, credential changes) are stripped from fixes and reported", "requires_human_review is forced true; the tool never self-approves", "Empty evidence or low confidence auto-flags a case", "Show output and symptoms are treated as untrusted (prompt-injection defence)"].map(t => h("li", {}, t)))),
    h("div", { class: "card" }, h("h3", {}, "Why a human stays in the loop"), h("p", { class: "sm muted", style: "margin:0" }, "A confident wrong answer is the dangerous failure. The review queue, calibration table and failure log exist so a wrong diagnosis is caught before anyone changes a device."))),
    h("h2", { class: "mb" }, "Failure log: where the model was wrong"), h("p", { class: "muted sm" }, "Recorded during development and transcribed here as examples. They are not live results."),
    ...f.map(x => h("details", {}, h("summary", {}, `${x.case_id} · ${x.concept} · ${x.verdict}`), h("p", {}, h("b", {}, "AI said: "), x.ai_said, x.confidence ? h("span", {}, " ", badge(x.confidence, CONF[x.confidence])) : null), h("p", {}, h("b", {}, "Actually: "), x.actually), h("p", { style: "margin-bottom:0" }, h("b", {}, "Reviewer: "), x.note, x.no_evidence ? h("div", { style: "color:var(--bad)", class: "sm" }, "The model cited no evidence.") : null))));
}

boot({ name: "NetSage AI", logo: "N", accent: "#34d399", accent2: "#38bdf8", tagline: "Auditable AI troubleshooting for Cisco networks.", needsKey: true,
  routes: [{ path: "/dashboard", nav: "d", label: "Dashboard", icon: "home", title: "Dashboard", render: dashboardPage },
    { path: "/diagnose", nav: "dg", label: "Diagnose", icon: "bolt", title: "Diagnose", render: diagnosePage },
    { path: "/cases", nav: "c", label: "Case library", icon: "list", title: "Case library", render: casesPage },
    { path: "/cases/:id", nav: "c", title: "Case", render: casePage },
    { path: "/history", nav: "h", label: "Review queue", icon: "check", title: "Review queue", render: historyPage },
    { path: "/history/:id", nav: "h", title: "Diagnosis", render: historyPage },
    { path: "/rules", nav: "r", label: "Rule checker", icon: "net", title: "Rule checker", render: rulesPage },
    { path: "/evaluation", nav: "e", label: "Evaluation", icon: "chart", title: "Evaluation", render: evalPage },
    { path: "/responsible", nav: "rai", label: "Responsible AI", icon: "shield", title: "Responsible AI", render: responsiblePage }] });
