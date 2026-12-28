# Demonstration runbook | The North Pole Bureau of Financial Recovery

**Version 1.1 · 28 December 2026 · Target duration 45 seconds**

## 1. Claim to prove

A personal agent on a Fly.io Sprite reopens a previously expired case while the owner is away, cites the new evidence and saves a verified PDF to Box. The merchant has not approved a refund. The example merchant, policies and purchases are fictional.

## 2. Prepare the evidence

Use a separate synthetic Box account. Create sibling folders **Inbox** and **Dossiers**. Configure their IDs privately. Keep the amendment outside Inbox until the recorded reveal. Use one UTF-8 text file per numbered document below, with each listed clause on its own line. Place the merchant name on the first line of each document. Use ISO dates and USD amounts. The exact wording below is fixture data.

### Stage A · Six files in Inbox

| File | Required content after the merchant line |
|---|---|
| 01-policy.txt | Use the three base clauses below |
| 02-toaster.txt | Receipt. Order NP-101. Purchased 2026-12-08. RGB Gaming Toaster. USD 249.99. Personalized: no. |
| 03-delivery.txt | Delivery confirmation. Order NP-101. Delivered 2026-12-10. |
| 04-socks.txt | Receipt. Order NP-102. Purchased 2026-12-08. Personalized Socks. USD 25.00. Personalized: yes. |
| 05-socks-delivery.txt | Delivery confirmation. Order NP-102. Delivered 2026-12-10. |
| 06-banana.txt | Receipt. Order NP-103. Purchased 2026-12-09. Bluetooth Banana. USD 49.00. Personalized: no. |

First line for every file, including the amendment and optional test document:

> Tinsel Supply

Base policy lines 2–4:

> B1. This policy applies to all Tinsel Supply purchases made in December 2026. All dates use America/Los_Angeles.
>
> B2. Returns close at the end of the 14th calendar day after delivery. Delivery is day zero. Proof of delivery is required for any return.
>
> B3. Personalized items are excluded from returns, including during holiday extensions.

### Stage B · Add only 07-holiday.txt

After the merchant line, add these two lines:

> H1. For purchases made from 2026-12-01 through 2026-12-24 inclusive, the return deadline is the later of the standard deadline and 2027-01-15.
>
> H2. The proof of delivery requirement and all exclusions remain in force.

### Expected results

| Check | Stage A | Stage B |
|---|---|---|
| Active case count | 3 | 3 |
| NP-101 | EXPIRED. Dec 10 + 14 days = Dec 24 | ELIGIBLE. H1 extends the deadline to Jan 15, 2027 |
| NP-102 | EXCLUDED by B3 | EXCLUDED by B3 and H2 |
| NP-103 | SUSPENDED pending delivery | SUSPENDED because H2 preserves B2 |
| Potential return value | $0.00 | $249.99 |
| Verified dossiers in a clean run | 0 | 1 for NP-101 |

These results hold from December 25, 2026 through January 15, 2027 inclusive in merchant time. Automated tests use the fixed date in [prd.md](prd.md). Outside the interval use the labeled recorded replay or create a separately documented fresh fixture. Never alter the live clock to manufacture results.

**Separate resumption test.** After preserving the recording, add 08-banana-delivery.txt with the merchant line and “Delivery confirmation. Order NP-103. Delivered 2026-12-20.” NP-103 becomes ELIGIBLE through January 15 under H1. The total becomes $298.99 and a second verified dossier appears. Keep this step outside the main replay.

### Separate cutoff and envelope tests

Use the fixed date in [prd.md](prd.md) and isolated test stores. Preserve the six source files and the genuine Stage B recording. Each alternative begins from its own fresh Stage A equivalent for NP-101, with the base policy, receipt and delivery. Keep the merchant line and H2 in each amendment. Use distinct source IDs for separate documents.

| Envelope | Evidence introduced | Expected assessment for NP-101 | Explanation |
|---|---|---|---|
| A | Original H1 and H2 | ELIGIBLE | December 8 falls inside H1. Deadline January 15, 2027. |
| B | Replace H1 in the incoming document with H1b below | EXPIRED | December 8 precedes the start by one day. Deadline December 24, 2026. |
| C | Introduce original H1 and H1c in separate files in the same scan | SUSPENDED | Two incompatible mandates of equal authority apply. Cite both and request clarification. |

> H1b. For purchases made from 2026-12-09 through 2026-12-24 inclusive, the return deadline is the later of the standard deadline and 2027-01-15.

> H1c. For purchases made from 2026-12-01 through 2026-12-24 inclusive, the return deadline is the later of the standard deadline and 2027-01-10.

Neither clause supersedes the other in C. Capture the conflict before applying any date arithmetic to the disputed extension. Test C again with the input order reversed.

**One-day control.** In another clean run use only B1–B3, NP-101 and an identical second receipt and delivery with order NP-104. Change only the second purchase date to 2026-12-09 and the identifiers needed to link the records. Both deliveries remain December 10. Both expire December 24 under B2. Add only the amendment from envelope B. NP-101 remains EXPIRED. NP-104 changes to ELIGIBLE through January 15. Expect exactly 24,999 eligible cents and one dossier for NP-104. Repeat with purchase dates swapped. The qualifying order must switch to NP-101.

**Placement.** Put the envelope choices and the paired result beside the public replay. Keep them out of the 45-second video and its three-case total. The separate examples use synthetic test time. Display the evaluation date and source excerpts on every outcome. Never reuse the Stage B dossier for B or C.

## 3. Rehearsal procedure

1. Prepare an isolated fresh run with its own database and empty output folder. Confirm the Box grant, model access, scheduled command and local date. Check that no unrelated documents or notifications appear on screen.
2. Run Stage A. Verify all three assessments and inspect B2 and B3. Capture the owner snapshot and redacted run ID. Close the owner UI. Keep any editor, polling tab or process that might trigger activity disconnected.
3. Add Stage B directly in Box. Do not press a scan button. Wait for a native scheduled run to finish before reopening the owner UI. Verify trigger, run timestamps and persistent case ID. Claim a wake from sleep only if platform evidence confirms prior sleep.
4. Inspect the revised deadline, unchanged exclusion, suspended case and potential value. Open the PDF from Box and verify its bytes against the local artifact. Run another unchanged scan and confirm no new decisions or files.
5. Export sanitized before and after snapshots plus the verified PDF. Review the public bundle and browser requests. During rehearsal B repeat the complete run with independent clean state. Record both run IDs and outcomes in the verification log.
6. Restore the normal schedule. Use the verified second run for capture or repeat if footage is unclear. Preserve the public replay and required access through judging. Never delete unrelated files to reset a demo.

## 4. Recording plan

| Time | Visual proof | Narration |
|---|---|---|
| 0–4 s | Bernard slams WINDOW EXPIRED onto the toaster receipt | “My $249.99 gaming toaster missed its return window.” |
| 4–10 s | Reveal the Bureau desktop, delivery date and B2 | “Bernard checked the delivery record. The deadline was December 24.” |
| 10–16 s | Close the owner UI. Add the holiday notice directly in Box | “I closed the Bureau. Then a holiday policy arrived in Box.” |
| 16–22 s | Show redacted scheduled run record and timestamp | “On its next scheduled check, my Fly.io Sprite reopened the case.” |
| 22–30 s | Appeals Court shows B2, H1 and January 15 | “The extension applies to my order. The Department has overturned its own decision.” |
| 30–35 s | Socks remain excluded. Banana awaits evidence | “The socks are still excluded. The banana still needs delivery proof.” |
| 35–42 s | Printer finishes. Open the actual Box PDF at the Decision Reversal Notice and reveal the unsent draft | “Bernard filed the evidence and prepared my request. Nothing was sent.” |
| 42–45 s | Potential return value and Bernard's closing note | “The Department regrets being temporarily incorrect.” |

Label any wait removed from the video with “Time compressed · Scheduled check”. Add readable captions. Show no owner URL tokens, signed links, personal account data or raw terminal environment. If a service fails, use recorded evidence with clear labeling. A manual rerun cannot prove unattended behavior.

## 5. Submission packet

**Agent name:** The North Pole Bureau of Financial Recovery

**Two-sentence description**

> Bernard is a personal agent on a Fly.io Sprite that checks Box for receipts and policy changes while you are away. When new evidence changes a deadline, his Christmas Appeals Court reopens the case, cites the relevant clauses and files a draft return dossier in Box.

**Suggested social post**

> My Christmas bureaucracy overturned its own decision over a $249.99 gaming toaster. Bernard runs on a Fly.io Sprite and checks Box while I’m away. The personalized socks are still my problem. @flydotio #Hackmas

Attach the actual short demo and include the public replay link. Publish and submit only with explicit owner authorization. In the form, list every Sprites connector actually used.

- [ ] Recheck the [official event page](https://fly.io/hackmas/) for current partner requirements and follow its submission link.
- [ ] Test the public GitHub repository, public demo page, captioned video, sample PDF and tagged post while signed out. Place the video and labeled interactive replay on the same public demo page.
- [ ] Confirm the repository explains the live architecture, setup, synthetic data, replay limits, tests and real connector usage. Remove credentials and private artifacts from the entire published history.
- [ ] Supply name, email, Fly account email if different, agent name, description, connectors, public repository, public demo and social post in the [official form](https://docs.google.com/forms/d/e/1FAIpQLSfyfa0GMCBakU0rt54H54aFKYaVroS7R0yL96fNtbItREuRxg/viewform).
- [ ] Internal target **January 1, 2027 at 22:00 IST**. The official form specifies **January 1 at 23:59 PST**, equivalent to **January 2, 2027 at 13:29 IST**. Submit ahead of that cutoff. Save confirmation and verify access through the January 4–7 announcement period.
