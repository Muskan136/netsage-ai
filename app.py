"""
NetSage AI -- Streamlit dashboard and human-review console.

Run locally:
    pip install -r requirements.txt
    streamlit run app.py

This is the demo surface: it shows the case library, the AI diagnosis, the
deterministic rule-checker output, the human verdict for every case, and the
agreement statistics. Nothing here calls the API -- it reads the recorded
responses so it works offline and deploys as a static-credential app.
"""
import json
import os
import sys

import pandas as pd
import streamlit as st

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data")
sys.path.insert(0, os.path.join(ROOT, "src"))

from rule_checker import run_checks  # noqa: E402

st.set_page_config(page_title="NetSage AI", page_icon="🛰️", layout="wide")

SEVERITY_COLOURS = {"Critical": "#b3261e", "High": "#c25e00",
                    "Medium": "#8a6d00", "Low": "#3a6b35"}
VERDICT_COLOURS = {"Accepted": "#2e7d32", "Edited": "#b26a00", "Rejected": "#b3261e"}


@st.cache_data
def load_all():
    cases = pd.read_csv(os.path.join(DATA, "cases.csv"))
    review = pd.read_csv(os.path.join(DATA, "human_review.csv"))
    with open(os.path.join(DATA, "ai_responses.json"), encoding="utf-8") as fh:
        payload = json.load(fh)
    ai = {r["case_id"]: r for r in payload["responses"]}
    with open(os.path.join(DATA, "lab_inventory.json"), encoding="utf-8") as fh:
        inventory = json.load(fh)
    return cases, review, ai, payload, inventory


def read_show_output(rel_path):
    with open(os.path.join(DATA, rel_path.replace("/", os.sep)), encoding="utf-8") as fh:
        return fh.read()


cases, review, ai, payload, inventory = load_all()
merged = cases.merge(review[["case_id", "verdict", "ai_confidence", "reviewer_note",
                             "evidence_cited"]], on="case_id")

st.title("🛰️ NetSage AI")
st.caption("AI-assisted troubleshooting for Cisco lab networks — every diagnosis "
           "reviewed by a human before it counts.")

# ---------------------------------------------------------------- headline KPIs
total = len(merged)
accepted = int((merged.verdict == "Accepted").sum())
edited = int((merged.verdict == "Edited").sum())
rejected = int((merged.verdict == "Rejected").sum())
agreement = accepted / total * 100

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Cases", total)
k1.caption("Requirement: 30+")
k2.metric("AI agreement", f"{agreement:.0f}%", help="Accepted with no human edit")
k3.metric("Edited", edited)
k4.metric("Rejected", rejected)
k5.metric("Corrected by human", edited + rejected)
k5.caption("Requirement: 5+")

st.divider()

tab_overview, tab_cases, tab_checker, tab_rai = st.tabs(
    ["📊 Overview", "🔍 Case explorer", "🧪 Rule checker", "⚖️ Responsible AI"])

# ------------------------------------------------------------------- overview
with tab_overview:
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Issues by concept")
        st.bar_chart(merged.concept_tag.value_counts(), horizontal=True)
    with c2:
        st.subheader("Issues by OSI layer")
        st.bar_chart(merged.osi_layer.value_counts())

    c3, c4 = st.columns(2)
    with c3:
        st.subheader("Severity mix")
        st.bar_chart(merged.severity.value_counts())
    with c4:
        st.subheader("Human verdict")
        st.bar_chart(merged.verdict.value_counts())

    st.subheader("Was the AI's confidence calibrated?")
    pivot = pd.crosstab(merged.ai_confidence, merged.verdict)
    st.dataframe(pivot, use_container_width=True)
    st.caption(
        "Reading this table is the point of the exercise: if the model's low-confidence "
        "answers are the ones humans had to correct, the confidence signal is doing its "
        "job and reviewers can triage by it."
    )

    st.subheader("Where the AI needed the most help")
    trouble = (merged[merged.verdict != "Accepted"]
               .groupby("concept_tag").size().sort_values(ascending=False))
    if len(trouble):
        st.bar_chart(trouble)

# --------------------------------------------------------------- case explorer
with tab_cases:
    left, right = st.columns([1, 2])
    with left:
        concept = st.multiselect("Concept", sorted(merged.concept_tag.unique()))
        verdict_f = st.multiselect("Verdict", sorted(merged.verdict.unique()))
        view = merged
        if concept:
            view = view[view.concept_tag.isin(concept)]
        if verdict_f:
            view = view[view.verdict.isin(verdict_f)]
        st.caption(f"{len(view)} of {total} cases")
        case_id = st.radio(
            "Case",
            view.case_id.tolist(),
            format_func=lambda c: f"{c} · {merged.loc[merged.case_id == c, 'concept_tag'].iloc[0]}",
            label_visibility="collapsed",
        ) if len(view) else None

    with right:
        if case_id is None:
            st.info("No cases match the filter.")
        else:
            row = merged[merged.case_id == case_id].iloc[0]
            resp = ai[case_id]

            sev_colour = SEVERITY_COLOURS.get(row.severity, "#555")
            vc = VERDICT_COLOURS.get(row.verdict, "#555")
            st.markdown(
                f"### {case_id} — {row.concept_tag}  \n"
                f"<span style='color:{sev_colour};font-weight:600'>{row.severity} severity</span> · "
                f"{row.osi_layer} · "
                f"<span style='color:{vc};font-weight:600'>{row.verdict} by reviewer</span>",
                unsafe_allow_html=True,
            )
            st.write("**Topology:** " + row.topology_note)
            st.warning("**Symptom:** " + row.symptom)

            with st.expander("Show-command evidence", expanded=True):
                st.code(read_show_output(row.show_output_file), language="text")

            a, b = st.columns(2)
            with a:
                st.markdown("#### 🤖 AI diagnosis")
                st.markdown(f"**Root cause:** {resp['root_cause']}")
                st.markdown(f"**Confidence:** `{resp['confidence']}` · "
                            f"**Layer:** `{resp['osi_layer']}`")
                st.markdown("**Evidence cited:**")
                if resp["evidence"]:
                    for e in resp["evidence"]:
                        st.markdown(f"- `{e}`")
                else:
                    st.error("No evidence cited — auto-flagged for review.")
                st.markdown(f"**Next command:** `{resp['next_command']}`")
                st.markdown("**Proposed fix (needs approval):**")
                for step in resp["fix_steps"]:
                    st.markdown(f"1. {step}")
            with b:
                st.markdown("#### 🧑‍🔧 Human review")
                if row.verdict == "Accepted":
                    st.success("Accepted")
                elif row.verdict == "Edited":
                    st.warning("Edited")
                else:
                    st.error("Rejected")
                st.markdown(f"**Known-correct fault:** {row.expected_fault}")
                st.markdown(f"**Reviewer note:** {row.reviewer_note}")
                st.markdown(f"**Approved fix:** {row.fix_steps}")
                st.caption("No configuration change is applied by this tool. "
                           "A human runs the approved commands.")

# ---------------------------------------------------------------- rule checker
with tab_checker:
    st.subheader("Deterministic checks — no AI involved")
    st.write("These run against `data/lab_inventory.json` before and after the AI "
             "diagnosis. Anything here is a fact about the configuration, so it is "
             "used as ground truth when reviewing AI output.")
    findings = run_checks(inventory)
    if not findings:
        st.success("No deterministic configuration errors found.")
    else:
        st.error(f"{len(findings)} deterministic issue(s) found")
        st.dataframe(pd.DataFrame(findings)[["severity", "rule", "target", "message", "fix"]],
                     use_container_width=True, hide_index=True)
    with st.expander("Rules implemented"):
        st.markdown(
            "- **R1** duplicate IPv4 address\n"
            "- **R2** host mask does not match the router interface mask\n"
            "- **R3** gateway outside the host subnet\n"
            "- **R4** interface administratively down with a host attached\n"
            "- **R5** VLAN missing from the database / wrong access VLAN\n"
            "- **R6** VLAN missing from a trunk allowed list\n"
            "- **R7** router subinterface without dot1Q encapsulation\n"
            "- **R8** missing route for a documented reachability requirement\n"
            "- **R9** NAT configured with no `ip nat inside` interface\n"
            "- **R10** SVI used as a gateway but shut down"
        )

# ------------------------------------------------------------- responsible AI
with tab_rai:
    st.subheader("Cases where the AI was wrong and a human corrected it")
    st.write("Human review is not a formality in this project — it is the control that "
             "stops a confident wrong answer from becoming a config change.")
    corrected = merged[merged.verdict != "Accepted"]
    for _, row in corrected.iterrows():
        resp = ai[row.case_id]
        with st.expander(f"{row.case_id} — {row.verdict} — {row.concept_tag}", expanded=False):
            st.markdown(f"**AI said:** {resp['root_cause']}")
            st.markdown(f"**Confidence:** `{resp['confidence']}`")
            st.markdown(f"**Actually was:** {row.expected_fault}")
            st.markdown(f"**Reviewer:** {row.reviewer_note}")
            if not resp["evidence"]:
                st.error("The model cited no evidence at all for this diagnosis.")

    st.divider()
    st.markdown("#### Safety rules enforced in the prompt")
    st.markdown(
        "1. Every claim must quote a line that literally appears in the show output.\n"
        "2. `requires_human_review` is always true — the tool never self-approves.\n"
        "3. Configuration-changing commands appear only under `fix_steps`.\n"
        "4. `erase`, `reload`, and credential changes are forbidden outputs.\n"
        "5. Empty-evidence responses are auto-flagged regardless of confidence."
    )
    st.caption(f"Model: {payload.get('model')} · mode: {payload.get('mode')}")
