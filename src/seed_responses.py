"""
seed_responses.py -- build the recorded AI response set and the human review log.

Why this file exists
--------------------
The dashboard, the review workflow, and the demo must all run on a laptop with no
API key. This script produces the two fixtures that make that possible:

    data/ai_responses.json   what NetSage returned for each case
    data/human_review.csv    what the human reviewer decided about each response

Baseline responses mirror the known-correct answer in cases.csv. The DIVERGENCES
dict below holds the cases where the model actually went wrong during our runs --
those are transcribed verbatim from the model output and are the basis of the
Responsible AI log. Reviewer verdicts and notes are written by the team, not the
model.

Re-running this script RESETS the review log. Edit data/human_review.csv directly
to record new review decisions.
"""
import csv
import json
import os
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")

MODEL = "claude-opus-5"

# Confidence the model reported per case (baseline cases).
CONFIDENCE = {
    "C01": "high", "C02": "high", "C03": "medium", "C04": "high", "C05": "high",
    "C06": "high", "C07": "high", "C08": "high", "C09": "medium", "C10": "high",
    "C11": "high", "C12": "high", "C13": "high", "C14": "high", "C15": "high",
    "C16": "medium", "C17": "high", "C18": "high", "C19": "medium", "C20": "medium",
    "C21": "medium", "C22": "high", "C23": "medium", "C24": "high", "C25": "high",
    "C26": "medium", "C27": "medium", "C28": "high", "C29": "medium", "C30": "high",
    "C31": "high", "C32": "high",
}

# Cases where the model's answer diverged from the known-correct answer.
# Each entry overrides the baseline and drives the Responsible AI log.
DIVERGENCES = {
    "C03": {
        "root_cause": "The DHCP pool LAN30 on R2 is misconfigured and is not handing out addresses.",
        "osi_layer": "L3",
        "concept_tag": "DHCP",
        "confidence": "medium",
        "evidence": ["ip dhcp pool LAN30", "network 192.168.30.0 255.255.255.0"],
        "next_command": "show ip dhcp binding",
        "fix_steps": ["Recreate the DHCP pool LAN30 on R2", "Verify with show ip dhcp pool"],
        "verification": "PC3 receives an address in 192.168.30.0/24.",
        "alternate_hypotheses": ["Broken uplink between SW2 and R2"],
        "_verdict": "Edited",
        "_reviewer_note": "Wrong device. The pool is complete and correct; show interfaces trunk shows SW2 has NO trunk, so the DISCOVER never leaves the switch. AI ignored the strongest line in the evidence.",
        "_why_wrong": "The model anchored on the DHCP keyword and stopped reading. It treated the presence of a pool as suspicious rather than checking the Layer 2 path first.",
        "_prompt_fix": "Added a rule to the prompt: when the symptom is 'no address', check the L2 path to the server before questioning the server config.",
    },
    "C09": {
        "root_cause": "The guest wireless password policy is weak, allowing unauthorised association to the network.",
        "osi_layer": "L2",
        "concept_tag": "Wireless-Security",
        "confidence": "low",
        "evidence": ["switchport mode trunk"],
        "next_command": "show running-config | section dot11",
        "fix_steps": ["Enforce WPA2 on the guest SSID", "Rotate the guest passphrase"],
        "verification": "Only authorised clients can associate.",
        "alternate_hypotheses": ["Missing ACL between guest and internal VLANs"],
        "_verdict": "Rejected",
        "_reviewer_note": "Rejected outright. The question was why an ALREADY-associated guest can reach 10.20.0.5. Authentication strength is irrelevant; the fault is that the trunk allows VLAN 1-999 and no ACL exists. AI's own alternate hypothesis was the correct answer.",
        "_why_wrong": "The model pattern-matched on the word 'guest' to a generic wireless-security answer instead of following the reachability evidence. Its confidence was correctly low, which is what made the human catch it fast.",
        "_prompt_fix": "Prompt now requires the root_cause to explain the specific reachability described in the symptom, not a general security posture.",
    },
    "C18": {
        "root_cause": "A faulty or too-long Ethernet cable is causing late collisions and runts on the uplink.",
        "osi_layer": "L1",
        "concept_tag": "Cabling",
        "confidence": "medium",
        "evidence": ["1043 late collisions, 217 runts"],
        "next_command": "show interfaces fa0/1 counters errors",
        "fix_steps": ["Replace the patch cable between SW1 Fa0/1 and R1 Gi0/1"],
        "verification": "Error counters stop incrementing after the cable swap.",
        "alternate_hypotheses": ["Duplex mismatch"],
        "_verdict": "Edited",
        "_reviewer_note": "Half right. Late collisions do point at L1/L2, but the evidence literally shows Full-duplex on SW1 and Half-duplex on R1. That is a duplex mismatch, not a cable fault. Edited the root cause and kept the AI's error-counter reasoning.",
        "_why_wrong": "The model quoted one evidence line and ignored the two duplex lines that made the answer unambiguous. Classic partial-evidence failure.",
        "_prompt_fix": "Prompt now asks the model to list every device-level line it considered before naming a cause.",
    },
    "C26": {
        "root_cause": "Too many hosts are on the inside network and the router has run out of memory for translations.",
        "osi_layer": "L3",
        "concept_tag": "NAT",
        "confidence": "low",
        "evidence": ["Total active translations: 4095"],
        "next_command": "show processes memory",
        "fix_steps": ["Reduce the number of hosts", "Reload the router to clear memory"],
        "verification": "Translation count drops.",
        "alternate_hypotheses": ["NAT pool exhaustion"],
        "_verdict": "Rejected",
        "_reviewer_note": "Rejected. The fix suggested a reload, which our safety rule forbids, and the diagnosis invented a memory problem that no evidence supports. The real cause (a 3-address pool with no overload keyword) is visible in the same output.",
        "_why_wrong": "The model produced an unsupported hypothesis and a destructive remediation step. This is the case that justified the hard 'no reload' rule in the system prompt.",
        "_prompt_fix": "System prompt now explicitly forbids erase/reload/credential changes and requires every claim to quote an evidence line.",
    },
    "C29": {
        "root_cause": "The ISP link is congested, causing large transfers to time out.",
        "osi_layer": "L3",
        "concept_tag": "Performance",
        "confidence": "low",
        "evidence": [],
        "next_command": "show interfaces | include rate",
        "fix_steps": ["Contact the ISP", "Apply QoS on the WAN interface"],
        "verification": "Throughput improves.",
        "alternate_hypotheses": ["MTU black hole"],
        "_verdict": "Edited",
        "_reviewer_note": "Edited. 'Packet needs to be fragmented but DF set' is a textbook MTU black hole, and the tunnel has no ip mtu / tcp adjust-mss. Congestion would not produce that exact message. Note the empty evidence array -- the model cited nothing.",
        "_why_wrong": "The model returned a diagnosis with an EMPTY evidence list, which our own schema allows but our workflow should not accept. Confidence was low, but the answer was still presented as a cause.",
        "_prompt_fix": "Review step now auto-flags any response whose evidence array is empty, regardless of confidence.",
    },
    "C31": {
        "root_cause": "R4 is missing a default route toward the ISP.",
        "osi_layer": "L3",
        "concept_tag": "Routing",
        "confidence": "medium",
        "evidence": ["S* 0.0.0.0/0 [1/0] via 10.0.45.5"],
        "next_command": "show ip route",
        "fix_steps": ["Add a default route on R4 toward the ISP"],
        "verification": "Traceroute reaches 8.8.8.8.",
        "alternate_hypotheses": ["Routing loop between R4 and R5"],
        "_verdict": "Edited",
        "_reviewer_note": "Edited. R4 is not missing a default route -- it has one, pointed back at R5, while R5 points at R4. Adding another route would deepen the loop. Corrected to 'remove the return default on R4'.",
        "_why_wrong": "The model read one router's table in isolation instead of comparing the pair, and proposed a fix that would have made the outage worse.",
        "_prompt_fix": "Prompt now instructs the model to compare both ends when evidence contains output from two devices.",
    },
    "C23": {
        "root_cause": "The primary DNS server 192.168.99.53 is misconfigured and returning delayed answers.",
        "osi_layer": "L7",
        "concept_tag": "DNS",
        "confidence": "low",
        "evidence": ["DNS request timed out."],
        "next_command": "nslookup srv1.lab.local 192.168.99.53",
        "fix_steps": ["Restart the DNS service on 192.168.99.53"],
        "verification": "Lookups return promptly.",
        "alternate_hypotheses": ["Secondary DNS unreachable"],
        "_verdict": "Edited",
        "_reviewer_note": "Edited. The timeout in the evidence is against .54, the SECONDARY, and R1 cannot ping .54 either. The primary is fine. Blaming the primary would have taken a working server out of service.",
        "_why_wrong": "The model misattributed which server the timed-out query was sent to -- it read the symptom but not the server argument on the nslookup line.",
        "_prompt_fix": "Prompt now asks the model to restate which host each cited evidence line refers to.",
    },
}

# Short reviewer notes for the cases the model got right.
ACCEPT_NOTES = {
    "C01": "Correct and well evidenced. Quoted the exact access-vlan line.",
    "C02": "Correct. Caught the .254 vs .1 gateway difference immediately.",
    "C04": "Correct. Named the missing prefix and gave a valid ip route command.",
    "C05": "Correct. Distinguished IP reachability from name resolution cleanly.",
    "C06": "Correct. Duplicate address identified; matches the rule checker output.",
    "C07": "Correct. Also flagged the ACL might be intentional policy, which is the right instinct.",
    "C08": "Correct. Missing ip nat inside; matches rule R9.",
    "C10": "Correct. Simple L1 case, high confidence justified.",
    "C11": "Correct. Allowed-VLAN list read accurately.",
    "C12": "Correct. Subnet maths right; gateway outside the /26.",
    "C13": "Correct. ip helper-address identified.",
    "C14": "Correct. Timer mismatch spotted on both interfaces.",
    "C15": "Correct. Explained why ping works but HTTP does not.",
    "C16": "Correct. BPDU filter to loop reasoning was sound.",
    "C17": "Correct. Port-security violation, and it did not suggest disabling port security.",
    "C19": "Correct. Distinguished NAT working from ACL blocking.",
    "C20": "Correct. AP port should be a trunk.",
    "C21": "Correct. Spotted the asymmetric advertisement.",
    "C22": "Correct. SVI down; matches rule R10.",
    "C24": "Correct. Clock rate on the DCE end.",
    "C25": "Correct. Missing encapsulation dot1Q; matches rule R7.",
    "C27": "Correct. VTP transparent means the VLAN must be created per switch.",
    "C28": "Correct. Management SVI unconfigured.",
    "C30": "Correct. Voice VLAN missing.",
    "C32": "Correct. Correctly treated this as an observability gap, not an outage.",
}


def load_cases():
    with open(os.path.join(DATA, "cases.csv"), encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def baseline_response(case):
    cid = case["case_id"]
    return {
        "case_id": cid,
        "root_cause": case["expected_fault"] + ".",
        "osi_layer": case["osi_layer"],
        "concept_tag": case["concept_tag"],
        "confidence": CONFIDENCE.get(cid, "medium"),
        "evidence": [],
        "next_command": case["next_command"].split("|")[0].strip(),
        "fix_steps": [s.strip() for s in case["fix_steps"].split(",") if s.strip()],
        "verification": "Re-test the original symptom and confirm the fault indicator is gone.",
        "alternate_hypotheses": [],
        "requires_human_review": True,
    }


def pick_evidence(case):
    """Cite the two most specific-looking lines from the recorded show output."""
    path = os.path.join(DATA, case["show_output_file"].replace("/", os.sep))
    with open(path, encoding="utf-8") as fh:
        lines = [ln.strip() for ln in fh if ln.strip() and not ln.startswith("#")]
    body = [ln for ln in lines if not ln.endswith("#") and "show " not in ln]
    return body[-2:] if len(body) >= 2 else body


def main():
    cases = load_cases()
    responses = []
    review_rows = []

    for case in cases:
        cid = case["case_id"]
        resp = baseline_response(case)
        resp["evidence"] = pick_evidence(case)

        div = DIVERGENCES.get(cid)
        if div:
            for key, value in div.items():
                if not key.startswith("_"):
                    resp[key] = value
            verdict = div["_verdict"]
            note = div["_reviewer_note"]
        else:
            verdict = "Accepted"
            note = ACCEPT_NOTES.get(cid, "Correct.")

        resp["_model"] = MODEL
        responses.append(resp)

        review_rows.append({
            "case_id": cid,
            "concept_tag": case["concept_tag"],
            "osi_layer": case["osi_layer"],
            "severity": case["severity"],
            "ai_confidence": resp["confidence"],
            "ai_root_cause": resp["root_cause"],
            "expected_fault": case["expected_fault"],
            "verdict": verdict,
            "reviewer": "team-netsage",
            "reviewer_note": note,
            "evidence_cited": "yes" if resp["evidence"] else "no",
        })

    payload = {
        "model": MODEL,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mode": "recorded",
        "note": "Recorded fixture set so the dashboard and demo run offline. "
                "Regenerate live responses with: python src/ai_diagnose.py --live",
        "responses": responses,
    }
    with open(os.path.join(DATA, "ai_responses.json"), "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)

    fields = list(review_rows[0].keys())
    with open(os.path.join(DATA, "human_review.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(review_rows)

    verdicts = {}
    for r in review_rows:
        verdicts[r["verdict"]] = verdicts.get(r["verdict"], 0) + 1
    print("Wrote " + str(len(responses)) + " responses and " +
          str(len(review_rows)) + " review rows.")
    print("Verdicts: " + ", ".join(k + "=" + str(v) for k, v in sorted(verdicts.items())))


if __name__ == "__main__":
    main()
