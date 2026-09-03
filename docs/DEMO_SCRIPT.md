# NetSage AI — Complete Demo & Submission Guide

Everything from opening your laptop to hitting submit. Follow it top to bottom.

**What you are making:** a ~7 minute screen recording with your voice, showing the project
working. Not a presentation. Not an edited film. Just your screen and you talking.

**Read this whole page once before you start.** Then keep it open on your phone (or print it)
so you can read the script while you record.

---

# PART 1 — Before you record (10 minutes)

## 1.1 Close everything distracting

Close WhatsApp, Instagram, email, Slack. A notification popping up mid-recording looks careless
and you will have to start over.

## 1.2 Open exactly two things

**Window 1 — Chrome.** Go to:

```
https://muskan136.github.io/netsage-ai/
```

Press **F11** to make it full screen. Press **Ctrl + 0** to reset zoom to 100%.

**Window 2 — a terminal.** You only need this for one 30-second section. Open PowerShell or
Command Prompt, and make the text bigger: right-click the title bar → Properties → Font → set
size to **20**. Then type this but **do not press Enter yet**:

```
cd F:\muskan\netsage-ai
```

## 1.3 Test your microphone

Press **Win + Alt + R** to start recording. Say "testing one two three." Press **Win + Alt + R**
again to stop. Go to `C:\Users\sahil\Videos\Captures`, play the file, and check you can hear
yourself clearly.

If you hear nothing: press **Win + G**, click the **microphone icon** so it is unmuted, then
test again.

**Do not skip this step.** Recording seven perfect minutes with a dead mic is the single most
common way this goes wrong.

## 1.4 Practice once without recording

Scroll through the page slowly while reading the script below out loud. Once. It will feel
awkward. That is normal, and it is why you practise.

---

# PART 2 — The recording

Press **Win + Alt + R**. A small red timer appears. You are live.

Speak slowly. Slower than feels natural. If you stumble on a word, pause for one second and say
the sentence again — small mistakes are invisible in a technical demo, and stopping to re-record
costs you far more time than they do.

---

## 0:00 — 0:50 · Opening

> **[You are at the top of the page, showing the big NetSage AI title]**

"Hello, my name is Muskan Sondhiya, and this is my project for the AICTE–Cisco Virtual
Internship 2026, in the AI domain. The project is called **NetSage AI**.

Let me start with the problem it solves. Junior network engineers usually know the individual
commands — they can type `show ip route`, they can type `show vlan brief`. What they struggle
with is connecting a **symptom** to a **root cause**. When a PC gets an IP address but still
cannot reach a server, is that a VLAN problem? Routing? DHCP? DNS? An access list? NAT? It could
be any of them, and the commands alone do not tell you which.

So NetSage AI is a troubleshooting assistant for Cisco lab networks. It reads the symptom and
the actual `show`-command output, and it suggests the likely root cause, the OSI layer, the next
command to run, and a fix.

But — and this is the important part, and it is the reason the project is built the way it is —
**it never gets the final word.** A human reviews every single diagnosis before it counts."

---

## 0:50 — 1:50 · The numbers

> **[Scroll down slightly so the five number boxes fill the screen. Point with your mouse as you
> say each one.]**

"Here are the headline results.

**32 lab cases**, covering 25 different fault types — VLAN, gateway, DHCP, DNS, static routing,
RIP, OSPF, access lists, NAT, wireless, spanning tree, and more.

**78% agreement** — that means on 25 of the 32 cases, the AI's answer matched our expert answer
and the reviewer accepted it without changing anything.

**7 human corrections.** Five cases where we edited the AI's answer, and two where we rejected it
completely. I am going to come back to those seven, because honestly they are the most
interesting part of this whole project.

**10 deterministic rules** — that is a Python script with no AI in it at all, which I will show
you shortly.

And this last one is the one I want you to notice: **zero fixes applied automatically.** Not
because the feature is unfinished. Because it is deliberately impossible. The tool has no way to
write to a network device."

---

## 1:50 — 2:50 · How it works

> **[Scroll to the "How it works" diagram.]**

"This is the architecture, and the order matters.

A case comes in — a symptom, plus real `show`-command output.

**First**, before any AI runs, it goes through the rule checker. Ten deterministic Python checks:
duplicate IP addresses, wrong subnet masks, a gateway outside the host's subnet, interfaces that
are shut down, missing VLANs, VLANs missing from a trunk, subinterfaces without dot1Q
encapsulation, missing routes, NAT without an inside interface, and an SVI that is down. No
model is involved in any of those. They are **facts**.

**Then** the AI gives its diagnosis. Root cause, a confidence level, the evidence it is relying
on, the next command, and proposed fix steps. Those are **opinions**.

And when the facts and the opinions disagree, the facts win. The checker beats the model, always.

**Then** — and this step is mandatory, it cannot be skipped — a human reviews it and marks it
Accepted, Edited, or Rejected. That is the only path to a fix actually being applied.

The AI proposes. It never disposes."

---

## 2:50 — 3:40 · The rule checker running

> **[Switch to your terminal window. Press Enter on the `cd` command you already typed, then
> type the command below and press Enter.]**

```
python src/rule_checker.py
```

"Let me show you that this is real and not just a diagram.

> **[The output appears. Scroll up so the findings are visible.]**

This is the deterministic checker running against our lab inventory. It found eleven issues.
Duplicate IP address on two PCs. A host whose subnet mask does not match the router. A gateway
that sits outside the host's own subnet. A port that is administratively shut down with a PC
plugged into it. A trunk that is missing a VLAN. A subinterface with no encapsulation. A missing
route. NAT configured without an inside interface.

No AI was involved in producing any of that. Which is exactly why, when the model disagrees with
this output, I trust this one."

---

## 3:40 — 5:10 · A real case, start to finish

> **[Switch back to Chrome. Scroll down to the big case table at the bottom. Type `C01` in the
> search box.]**

"Now let me walk one complete case, end to end.

**Case C01.** The symptom: PC1 has a valid static IP address, 192.168.10.5, with a /24 mask —
and it cannot ping its own gateway at 192.168.10.1. Everything looks correct on the PC.

The evidence we collected was two commands: `show vlan brief`, and `show run interface fa0/1`.

The AI's answer: access port FastEthernet 0/1 is assigned to **VLAN 1**, when it should be in
**VLAN 10**. So the PC is sitting in a different broadcast domain from its own gateway. High
confidence.

And here is what I care about most — look at the **evidence** field. It quotes the line
`switchport access vlan 1`. That is a line that literally appears in the show output. It did not
invent it, it did not paraphrase it. Every claim the model makes has to be traceable to a real
line, or the prompt tells it to lower its confidence and say the evidence is insufficient.

Next command it suggests: `show interfaces fa0/1 switchport`.

Now the human review. The diagnosis arrives marked `requires_human_review: true` — always, on
every single response. I compare it against the known-correct answer, and I mark it Accepted,
Edited, or Rejected. This one is correct and properly evidenced, so: **Accepted**.

The fix is two lines in configuration mode — `interface FastEthernet 0/1`, then
`switchport access vlan 10`.

And then verification: the ping to 192.168.10.1 now succeeds, and `show vlan brief` shows Fa0/1
listed under VLAN 10. Broken, diagnosed, reviewed, fixed, verified."

---

## 5:10 — 6:40 · Where the AI got it wrong

> **[Scroll up to the "Where the AI was wrong" section with the cards.]**

"This section is the part I am most proud of, and it is the part that says the most about the
project.

**Case C26.** NAT stops working for most hosts on the network. The AI said the router had run out
of memory for translations — and its recommended fix was to **reload the router**.

Nothing in the evidence supported a memory problem. It invented it. And the real cause was
visible in the very same output: a NAT pool with only three addresses, sitting at 100 percent
allocated, with almost 1900 misses, and no `overload` keyword. We rejected this one outright.

And it changed the design. That single answer is why the system prompt now has a hard rule
forbidding `erase`, `reload`, and credential changes. Because a wrong diagnosis wastes an
afternoon — but a destructive fix applied on a hunch takes down a network.

**Case C09.** A guest WiFi client could reach an internal file server, which security policy
forbids. The AI said the guest wireless password policy was weak.

That is not the question. The client is **already connected** — password strength is irrelevant
to what they can reach afterwards. The real fault was that the trunk allowed VLANs 1 through
999, and there was no access list isolating guests at all. Rejected.

And here is the detail I find genuinely interesting: the correct answer was sitting right there
in the model's own `alternate_hypotheses` field. It knew. It just ranked it second.

**Case C29.** The model gave a root cause and cited **zero evidence** — an empty evidence list.
It blamed ISP congestion, when the output literally said "packet needs to be fragmented but DF
set," which is a textbook MTU problem. Our schema allowed an empty evidence list; our workflow
should not have. So now, any answer with no evidence gets automatically flagged for review no
matter how confident it sounds.

The pattern across all seven corrections is worth naming: **the failure was never bad writing.**
Every wrong answer was fluent, plausible, and sounded confident. What separated the wrong ones
from the right ones was evidence discipline — how much of the available evidence they actually
used. That is measurable, so we made the workflow measure it."

---

## 6:40 — 7:10 · Closing

> **[Scroll to the very bottom, where your name and links are.]**

"One last thing. I checked the accessibility of my own dashboard colours instead of just
trusting them, and the check caught a real problem: under red–green colour blindness, the green
I used for Accepted and the red I used for Rejected are almost identical. So a colour-blind
reviewer could not have told them apart. I fixed it by giving every verdict an icon and a written
label, so colour is only reinforcement and never the actual signal.

I think that fits the theme of the whole project: do not trust the thing that looks fine —
verify it.

So, to summarise: 32 cases, 10 deterministic checks, structured evidence-bound prompts, a
documented log of every time the AI was wrong, and a human in the loop on every single diagnosis.

The dashboard is live at **muskan136.github.io/netsage-ai**, and all the code is on my GitHub at
**github.com/Muskan136/netsage-ai**.

Thank you for watching."

> **[Press Win + Alt + R to stop recording.]**

---

# PART 3 — After recording (10 minutes)

## 3.1 Watch it back

Go to `C:\Users\sahil\Videos\Captures` and play your video.

Check three things:
- Can you hear your voice clearly the whole way through?
- Is the text on screen readable?
- Is it between 5 and 10 minutes?

If yes to all three, you are done. **Do not re-record chasing perfection** — a clear, honest
7-minute walkthrough beats a polished 12-minute one, and going over 10 minutes breaks the
requirement.

## 3.2 Rename it

Right-click the file → Rename:

```
NetSage-AI-Demo-Muskan-Sondhiya.mp4
```

## 3.3 Put it on Google Drive

1. Go to **drive.google.com**
2. Drag the video file in
3. Wait for the upload to finish
4. Right-click the file → **Share**
5. Under "General access", change **Restricted** to **Anyone with the link**
6. Click **Copy link**

**Test the link.** Paste it into a private/incognito window. If it asks for permission, step 5
did not save — go back and do it again. A link the graders cannot open is the same as no video.

---

# PART 4 — Submitting

Go to: **https://forms.gle/zFmd54PwYff8rBDz5**

Upload or paste these four things:

| # | What | Where it is |
|---|---|---|
| 1 | Project files (ZIP) | `F:\muskan\NetSage-AI-Submission.zip` |
| 2 | Course completion certificates | Download from your Cisco NetAcad / AICTE portal |
| 3 | Demo video link | The Google Drive link you just copied |
| 4 | Project links | See below |

**Your project links:**

```
Live dashboard:  https://muskan136.github.io/netsage-ai/
Source code:     https://github.com/Muskan136/netsage-ai
```

**If the form has a description or "about your project" box, paste this:**

> **NetSage AI** — an AI-assisted troubleshooting helper for Cisco Packet Tracer lab networks
> with mandatory human review. 32 lab cases covering VLAN, gateway, DHCP, DNS, routing
> (static/RIP/OSPF), ACL, NAT, wireless and STP, each with real show-command evidence. A
> structured JSON prompt returns root cause, confidence, quoted evidence, next command and fix
> steps; a separate deterministic Python checker validates 10 classes of configuration error with
> no AI involved and outranks the model on any disagreement. Every diagnosis requires a human
> verdict — Accepted, Edited or Rejected. The AI matched our expert answer on 78% of cases and was
> corrected by a human on 7, including one case where it recommended reloading a router on no
> evidence, which is why the system prompt now forbids destructive remediation.
> Live dashboard: https://muskan136.github.io/netsage-ai/

## Last step

After you hit Submit, **take a screenshot of the confirmation page** and save it. The
announcement specifically asks you to keep a copy of your final submission.

---

# Quick reference card

| | |
|---|---|
| Start/stop recording | `Win + Alt + R` |
| Videos saved to | `C:\Users\sahil\Videos\Captures` |
| Dashboard | https://muskan136.github.io/netsage-ai/ |
| GitHub | https://github.com/Muskan136/netsage-ai |
| ZIP to upload | `F:\muskan\NetSage-AI-Submission.zip` |
| Form | https://forms.gle/zFmd54PwYff8rBDz5 |
| Target length | 7 minutes (must be 5–10) |

---

## One honest note

If a grader asks whether the AI responses were generated live: say plainly that the responses
checked into `data/ai_responses.json` are **saved output**, kept in the repo so the dashboard and
this demo run without an API key. The live pipeline — `python src/ai_diagnose.py --live` — is
real and runs against `claude-opus-5`. That is documented in the README and in the limitations
section of the Responsible AI log.

Being straightforward about that reads as competence. Overclaiming does the opposite.
