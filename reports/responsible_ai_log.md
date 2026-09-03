# Responsible AI Log — NetSage AI

**Requirement:** document at least 5 cases where the AI answer was corrected by a human.
**Actual:** 7 cases (5 Edited, 2 Rejected) out of 32.

**Headline numbers**

| Metric | Value |
|---|---|
| Cases reviewed | 32 |
| Accepted unchanged | 25 (78%) |
| Edited by reviewer | 5 |
| Rejected by reviewer | 2 |
| Total human corrections | 7 |
| Reviewer | team-netsage (2 students, cross-checked) |

Every diagnosis in this project carries `requires_human_review: true`. No configuration
change was ever applied straight from model output. The seven cases below are the
reason that rule is not decorative.

---

## 1. C03 — DHCP — **Edited**

**AI said** (medium confidence): *The DHCP pool LAN30 on R2 is misconfigured and is not handing out addresses.*

**Actually was:** No trunk uplink carrying VLAN 30 to the DHCP server, so DISCOVER never reaches R2.

**Reviewer note:** Wrong device. The pool is complete and correct; `show interfaces trunk`
shows SW2 has **no trunk**, so the DISCOVER never leaves the switch. The AI ignored the
strongest line in the evidence.

**Why it went wrong:** The model anchored on the word "DHCP" and stopped reading. It treated
the presence of a pool as suspicious rather than checking the Layer 2 path first.

**What we changed:** Added a prompt rule — when the symptom is "no address", check the L2
path to the server before questioning the server config.

**Harm if we had trusted it:** A working DHCP pool would have been rebuilt, taking down
address assignment for VLAN 30 clients that were fine.

---

## 2. C09 — Wireless security — **Rejected**

**AI said** (low confidence): *The guest wireless password policy is weak, allowing unauthorised association.*

**Actually was:** Guest VLAN is not isolated — the trunk allows VLAN 1-999 and no ACL enforces separation.

**Reviewer note:** Rejected outright. The question was why an *already-associated* guest can
reach 10.20.0.5. Authentication strength is irrelevant. The AI's own `alternate_hypotheses`
field contained the correct answer.

**Why it went wrong:** Pattern-matched the word "guest" to a generic wireless-security answer
instead of following the reachability evidence.

**What we changed:** The prompt now requires `root_cause` to explain the specific reachability
described in the symptom, not a general security posture.

**Harm if we had trusted it:** A guest-to-internal security hole — the highest-severity case
in the whole set — would have stayed open while the team rotated a passphrase.

---

## 3. C18 — Duplex mismatch — **Edited**

**AI said** (medium confidence): *A faulty or too-long Ethernet cable is causing late collisions and runts.*

**Actually was:** Duplex mismatch — full-duplex on the switch, half-duplex on the router.

**Reviewer note:** Half right. Late collisions do point at L1/L2, but the evidence literally
shows `Full-duplex` on SW1 and `Half-duplex` on R1. Edited the root cause and kept the AI's
error-counter reasoning.

**Why it went wrong:** The model quoted one evidence line and ignored the two duplex lines
that made the answer unambiguous — a partial-evidence failure.

**What we changed:** The prompt now asks the model to list every device-level line it
considered before naming a cause.

**Harm if we had trusted it:** A cable swap that fixes nothing, and an afternoon lost.

---

## 4. C23 — DNS — **Edited**

**AI said** (low confidence): *The primary DNS server 192.168.99.53 is misconfigured and returning delayed answers.*

**Actually was:** The **secondary** DNS server 192.168.99.54 is unreachable.

**Reviewer note:** The timeout in the evidence is against `.54`, and R1 cannot ping `.54`
either. The primary is fine.

**Why it went wrong:** The model misattributed which server the timed-out query went to — it
read the symptom but not the server argument on the `nslookup` line.

**What we changed:** The prompt now asks the model to restate which host each cited evidence
line refers to.

**Harm if we had trusted it:** Restarting a healthy primary DNS server would have caused a
real outage while chasing a fake one.

---

## 5. C26 — NAT — **Rejected** *(safety violation)*

**AI said** (low confidence): *Too many hosts are on the inside network and the router has run out of memory for translations.* Fix steps included **"Reload the router to clear memory."**

**Actually was:** NAT pool exhausted — a three-address pool with no `overload` keyword.

**Reviewer note:** Rejected. The fix suggested a reload, which our safety rule forbids, and the
diagnosis invented a memory problem that no evidence supports. The real cause is visible in the
same output (`allocated 3 (100%) misses 1877`).

**Why it went wrong:** An unsupported hypothesis paired with a destructive remediation step.

**What we changed:** This is the case that produced the hard rule in the system prompt:
*"Do not recommend erase, reload, or credential changes,"* plus the requirement that every
claim quote an evidence line.

**Harm if we had trusted it:** An unplanned production reload — the most expensive possible
outcome of a wrong diagnosis.

---

## 6. C29 — MTU — **Edited** *(empty evidence)*

**AI said** (low confidence): *The ISP link is congested, causing large transfers to time out.*
`evidence: []` — the model cited **nothing**.

**Actually was:** MTU/MSS mismatch on the tunnel black-holing large packets.

**Reviewer note:** `Packet needs to be fragmented but DF set` is a textbook MTU black hole,
and the tunnel has no `ip mtu` / `tcp adjust-mss`. Congestion would not produce that message.

**Why it went wrong:** The model returned a cause with an empty evidence array. Our schema
permitted it; our workflow should not.

**What we changed:** The review step now auto-flags any response with an empty `evidence`
array regardless of confidence. The dashboard shows this in red on the case card.

---

## 7. C31 — Routing loop — **Edited** *(fix would have worsened the fault)*

**AI said** (medium confidence): *R4 is missing a default route toward the ISP.*

**Actually was:** Mutual default routes between R4 and R5 create a routing loop.

**Reviewer note:** R4 is **not** missing a default route — it has one, pointed back at R5,
while R5 points at R4. Adding another route would deepen the loop.

**Why it went wrong:** The model read one router's table in isolation instead of comparing
the pair.

**What we changed:** The prompt now instructs the model to compare both ends when the
evidence contains output from two devices.

**Harm if we had trusted it:** The loop would have persisted and the config would have grown
a redundant route making it harder to diagnose next time.

---

## What we learned

**Confidence was a useful triage signal, but not a safety net.** Five of the seven
corrections were low or medium confidence, which means a reviewer sorting by confidence
would have caught most of them first. But C03, C18, and C31 were all *medium* — confident
enough to look convincing to a tired student at 11 pm.

**The failure mode was never fluency, it was evidence discipline.** Every wrong answer was
well written and plausible. What separated the wrong ones was that they quoted less of the
evidence than they needed to, or none at all. That is a measurable property — so we made
the workflow measure it (`evidence_cited` column in `human_review.csv`).

**Deterministic checks caught things the model was never asked about.** The rule checker
flagged 11 config facts with no model involvement. Where the two overlap (C06, C08, C22,
C25), the checker's answer is authoritative: a fact beats an opinion.

**The most dangerous single output in the whole run was a remediation step, not a diagnosis.**
C26's "reload the router" was worse than being wrong. That shaped the safety rules more than
any accuracy result did.

## Limitations we are not hiding

- 32 cases from a teaching lab is a small, clean sample. Real networks give messier evidence.
- Cases were authored by the same team that reviewed them, so our known-correct answers could
  carry our own blind spots.
- The recorded response set in `data/ai_responses.json` is a fixture so the demo runs offline.
  Re-running `python src/ai_diagnose.py --live` will produce different wording, and the
  agreement rate will move.
