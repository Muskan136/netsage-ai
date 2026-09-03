# Demo Video Script — NetSage AI (target 7 minutes)

The submission asks for 5–10 minutes showing: **a broken case → AI output → human review →
fix → verification.** This script covers all five beats. Record with OBS Studio, Windows
Game Bar (`Win + G`), or Zoom screen-share-and-record.

**Before you start**

```bash
streamlit run app.py
```

Have open: the browser at `localhost:8501`, a terminal, and Packet Tracer with the C01
topology if you built it.

---

## 0:00 — 0:45 · The problem (talking head or slide)

> "Junior network engineers know the commands but struggle to connect a symptom to a root
> cause. A PC gets an IP but can't reach a server — is that VLAN, routing, DHCP, DNS, ACL or
> NAT? NetSage is a troubleshooting assistant for Cisco lab networks. It reads the symptom and
> the show output and proposes a cause, the OSI layer, the next command and a fix. And it
> never gets the last word — a human reviews every diagnosis before it counts."

## 0:45 — 1:30 · Dashboard overview

Show the top of the app. Point at the KPI row.

> "32 cases across VLAN, gateway, DHCP, DNS, routing, ACL, NAT, wireless, STP and more.
> The AI agreed with our expert answer on 78% of them. Seven needed a human correction —
> five edited, two rejected outright. Those seven are the most useful part of this project
> and I'll come back to them."

Scroll through the Overview tab: issues by concept, by OSI layer, severity mix, and the
confidence-vs-verdict table.

> "This table is the one I care about — it tells us whether the model's confidence is
> honest. Most of the corrections sit in the low and medium rows, which means a reviewer
> can triage by confidence."

## 1:30 — 2:15 · The deterministic checker (no AI)

Switch to the terminal:

```bash
python src/rule_checker.py
```

> "Before any AI runs, this does. Ten deterministic rules — duplicate IPs, wrong masks,
> gateway outside the subnet, interfaces shut, missing VLANs, trunk allowed-lists, missing
> dot1Q encapsulation, missing routes, NAT without an inside interface, SVIs down. Eleven
> findings on our lab, and no model was involved in any of them. These are facts, so when
> the checker and the AI disagree, the checker wins."

Show the **🧪 Rule checker** tab in the app showing the same findings.

## 2:15 — 4:00 · A broken case, end to end (the core beat)

Go to **🔍 Case explorer**, select **C01**.

**Broken state:**
> "PC1 has a valid static IP, 192.168.10.5/24, and cannot ping its gateway."

Expand the show-command evidence.
> "Here's the evidence a student would collect: `show vlan brief` and `show run interface
> fa0/1`."

**AI output:**
> "NetSage says: access port Fa0/1 is in VLAN 1 instead of VLAN 10. High confidence. And
> critically — look at the evidence field. It quotes `switchport access vlan 1`, a line that
> literally appears in the output. It didn't invent anything. Next command: `show interfaces
> fa0/1 switchport`. Fix: set the access VLAN to 10."

**Human review:**
> "Now the part that makes this responsible. The diagnosis arrives marked
> `requires_human_review: true`. I compare it against the known-correct answer, and I mark it
> Accepted, Edited or Rejected. This one is correct and well evidenced — Accepted."

**Fix + verification** (Packet Tracer, or narrate over the fix_steps):
```
SW1(config)# interface FastEthernet0/1
SW1(config-if)# switchport access vlan 10
```
```
PC1> ping 192.168.10.1
Reply from 192.168.10.1: bytes=32 time<1ms TTL=255
```
> "Fixed and verified. Ping succeeds, and `show vlan brief` now lists Fa0/1 under VLAN 10."

## 4:00 — 6:00 · Where the AI was wrong (the strongest section)

Go to the **⚖️ Responsible AI** tab. Open **C26** and **C09**.

**C26 — Rejected:**
> "This is the case that shaped our whole safety design. NAT stops working for most hosts.
> The AI claimed the router ran out of memory and recommended — reloading the router. Nothing
> in the evidence supports a memory problem, and the real cause is right there in the same
> output: a three-address NAT pool at 100% allocation with no `overload` keyword. We rejected
> it. And we added a hard rule to the system prompt: never recommend erase, reload, or
> credential changes. If a student had trusted that output, they'd have reloaded a production
> router for nothing."

**C09 — Rejected:**
> "A guest Wi-Fi client can reach an internal file server. The AI said the guest password
> policy was weak. That's not the question — the client is already associated. The real fault
> is that the trunk allows VLANs 1 through 999 and there's no ACL. Interesting detail: the
> correct answer was sitting in the model's own `alternate_hypotheses` field. It knew, and it
> ranked it second."

**C29 — the empty evidence case:**
> "And here the model returned a root cause citing zero evidence. Our schema allowed it; our
> workflow shouldn't. So the review step now auto-flags any answer with an empty evidence
> array, no matter how confident it sounds."

## 6:00 — 6:45 · What we'd tell another team

> "Three things. One: the failure mode was never bad writing — every wrong answer was
> fluent and plausible. What separated them was evidence discipline, and that's measurable,
> so we measure it. Two: confidence is a good triage signal but not a safety net — three of
> our seven corrections were medium confidence, convincing enough to fool a tired student.
> Three: the most dangerous thing the model produced wasn't a wrong diagnosis, it was a
> destructive remediation step. Constrain the actions, not just the answers."

## 6:45 — 7:00 · Close

> "NetSage AI. 32 cases, 10 deterministic checks, structured evidence-bound prompts, and a
> human in the loop on every single diagnosis. Code and dashboard are at [your GitHub URL].
> Thanks for watching."

---

## Recording checklist

- [ ] Screen resolution 1920×1080, browser zoom 100%
- [ ] Close notifications, Slack, email
- [ ] Terminal font bumped to 16pt+ so commands are legible
- [ ] Say the case ID out loud when you open one — graders scrub through video
- [ ] Show at least one real ping failing and then succeeding
- [ ] Keep it under 10 minutes; 7 is comfortable
- [ ] Export MP4, 1080p, and upload to Drive/YouTube-unlisted; put the link in the form
