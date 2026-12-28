# Implementation plan | The North Pole Bureau of Financial Recovery

**Version 1.1 · 28 December 2026 · Solo developer release plan**

All tasks start unchecked. This is a development plan, not evidence of a completed build. Dates are IST planning targets. Protect the release gates before optional polish. Start with [AGENTS.md](AGENTS.md), [prd.md](prd.md) and [ARCHITECTURE.md](ARCHITECTURE.md).

## 1. Execution order

### T01 · Validate the platform · Dec 28 · R01, R07, R10

- [x] Inspect the repository, toolchain and event requirements. Record the starting state in [verification](docs/verification.md).
- [x] Prepare and test the [isolated transfer probe](docs/platform.md) offline. This check provides no live integration evidence.
- [ ] Observe the actual gateway response to TXT and PDF content requests. Preserve the redirect boundary and record only redacted results. [Owner setup](docs/windows-setup.md) pending. No paid usage approved. Inference budget $0.
- [ ] Confirm the project was built within the event window. Use a dedicated synthetic Box account and a Sprites 2 instance.
- [ ] Discover the Box connector from the target Sprite. Read one text fixture, create a test output folder, upload a PDF and download it for byte verification. Keep probe outputs separate from demo folders.
- [ ] Register a finite scheduled command. Prove it can access the same persistent marker and connector with the UI closed. Check a second scheduled run after sleep. Record trigger, times and redacted run references.
- [ ] Test runtime inference on a receipt, delivery statement and policy. Confirm model access, output shape, cost limits and a private path to the owner UI. Record the selected model and deployment method.

**Gate A.** A real read, write, verified download and scheduled command must work on the target account. Continue local fixture work if blocked. Keep live integration explicitly open.

### T02 · Establish the project and fixtures · Dec 28 · R02–R04

- [x] Scaffold React, Vite and TypeScript in web/ and Python FastAPI in backend/. Add dependency locks, test configuration, sanitized environment examples and ignore rules before using credentials.
- [x] Create the eight text fixtures from [DEMO.md](DEMO.md). Keep Stage A, Stage B and the resumption test distinct.
- [x] Add fixed-clock tests for both deadlines and all three orders' window outcomes using supplied facts. Document extraction and complete evaluator checks remain in T03.
- [x] Define typed evidence, case, decision and export models. Add SQLite migrations, uniqueness checks and restart tests. Establish the verification log in docs/verification.md during implementation.
- [x] Document and verify install, test, build and migration commands from a fresh local setup.
- [ ] Document scan, replay export and recovery commands in the project README. Verify each command from a clean setup when implemented.

### T03 · Evidence and decisions · Dec 29 · R01–R06, R11, R13

- [ ] Implement folder validation, paginated discovery, bounded parsing, structured extraction, citation validation and duplicate detection.
- [ ] Add exact order grouping, policy matching, suspended review, exclusion precedence, holiday calculations, monetary totals and stable queue ordering.
- [ ] Persist source revisions, reasons, events and decision fingerprints. Handle replaced and withdrawn documents. Reevaluate on evidence changes and local date changes.
- [ ] Wire the finite scan command to the native schedule. Test overlapping scans, partial listings, rejected inputs and missed runs.

- [ ] Run the paired cutoff test and all three envelope inputs in [DEMO.md](DEMO.md). Verify assessment changes and invariance under shuffled file order. Defer PDF assertions to T04.

**Gate B.** Pass V01–V06 below. Test scan recovery now and complete V09 after PDF export is available. Show the correct reversal in SQLite with no browser or frontend involved.

### T04 · Deliver the complete private workflow · Dec 30 · R05–R09, R11, R13, R14

- [ ] Implement staged PDF rendering, stable paths, upload reconciliation and verified download. Include the draft, calculation and evidence history.
- [ ] Implement private read routes, freshness controls and a minimal end-to-end owner view. Confirm no merchant action is possible.
- [ ] Complete one real three-case investigation, close the UI before the amendment and verify the new dossier independently in Box.
- [ ] Implement the filing cabinet, evidence drawer, Appeals Court and responsive clerk panel from [DESIGN.md](DESIGN.md).

- [ ] Verify the embedded Decision Reversal Notice and complete V13. Freeze the evaluator and run V14 before preparing the replay. Use a second blind set for pass two, even if pass one succeeds. Preserve first-run errors.

**Gate C.** Pass V07–V09 and V13–V14 and inspect the private workflow. A verified file must open from Box. A local preview alone does not clear the gate.

### T05 · Public experience and rehearsal · Dec 31 · R09–R15

- [ ] Finish original Bernard artwork, stamps, printer, keyboard paths, reduced motion and opt-in audio. Check error and stale states.
- [ ] Export allowlisted replay data and the verified PDF. Build a separate static demo page with no owner configuration. Validate signed-out access in an isolated preview. Pass V10 and V11.
- [ ] Capture the alternatives and build the accessible envelope comparison. Complete V15 and repeat V10–V11 on the entire bundle.
- [ ] Perform full rehearsal A from clean state. Save the redacted verification record and review footage. Resolve defects before rehearsal B.

### T06 · Release · Jan 1 · R01–R15

- [ ] Run the automated suite, production build and dependency checks from a clean checkout. Perform independent rehearsal B with fresh inputs and outputs.
- [ ] Capture the 45-second demo, caption it and verify the preview. Repeat affected checks after any fix.
- [ ] Reconcile every requirement, test and known limitation. Verify the submission packet and current sponsor terms in [DEMO.md](DEMO.md).
- [ ] Obtain explicit authorization for external publication and submission. Publish the repository, demo and tagged post. Verify the links while signed out and clear Gate D before submitting once. Target 22:00 IST on January 1. Retain confirmation and monitor availability through judging.

**Gate D.** All V01–V15 checks pass twice as applicable. A blocked check remains open. Never mark a rehearsal passed using mocked external services.

## 2. Verification matrix

| Test | Requirements | Stimulus and expected result |
|---|---|---|
| V01 | R01, R02 | Scan six Stage A files in different orders and across pages. Exactly three stable cases, zero eligible cents and no verified dossier. |
| V02 | R03, R04 | Test NP-101 on Dec 24 and Dec 25 without H1. Eligible through Dec 24, expired Dec 25. With H1, eligible Jan 15 and expired Jan 16. Test merchant midnight against a different browser zone. |
| V03 | R03, R04, R05 | Add H1 and H2. Only NP-101 becomes eligible. Preserve the old reason, B2 calculation and H1 citation. NP-102 stays excluded and NP-103 stays suspended. |
| V04 | R02, R03, R11 | Duplicate and rename receipts, introduce a different order and conflicting amount, then remove the conflict. No double count. Preserve audit history and resume only after resolution. |
| V05 | R03, R08 | Supply fabricated quotes, embedded instructions, unsupported PDFs and ambiguous merchant evidence. No unsupported approval, remote action or invented source. |
| V06 | R04, R06 | Exercise deadlines today, tomorrow and two days away. Only the first two are urgent. Test value and ID tie-breakers. Stage B totals 24,999 cents. Separate resumption totals 29,899 cents. |
| V07 | R01, R05, R11 | Close the UI, introduce the amendment and verify a scheduled investigation. Restart and repeat unchanged. No duplicate decision, model extraction or export. |
| V08 | R07, R08, R11 | Interrupt after remote upload. Retry and verify matching bytes. A mismatched destination must fail safely. Read the entire printed draft and confirm no contact occurred. |
| V09 | R03, R05, R11 | Simulate overlapping commands, revoked access and partial listing. Preserve previous snapshot with stale labeling. Restore access and withdraw H1 on Dec 28. NP-101 becomes expired again and the old PDF becomes historical. |
| V10 | R06, R09 | Test 360, 768 and 1440 px widths, keyboard, zoom, contrast, motion off, muted audio, long evidence, stale and failed exports. No inaccessible critical action. |
| V11 | R08, R10 | Inspect public bundle, history and browser traffic. No secrets, private URLs, privileged calls, uploads or route to live data. Sample PDF works signed out. |
| V12 | R01, R07, R10, R12 | Two clean rehearsals match [DEMO.md](DEMO.md). Check the public video, repository, actual connectors, tagged post, deadline and entry fields before one authorized submission. |
| V13 | R05, R07, R13 | Run the December 8 and 9 pair, then swap dates. Only the qualifying order receives a verified PDF with both deadlines and the controlling quotation. Inspect it in grayscale. |
| V14 | R03, R04, R14 | Run the unfamiliar merchant protocol below. Score every case, publish limitations and check the release conditions. |
| V15 | R09, R10, R15 | Compare all three assets to evaluator outputs, reverse conflict order and test reset, missing assets and keyboard navigation. No live calls or changes to the replay total. |

### Unfamiliar merchant protocol

After freezing the code, prompts and rules, prepare fresh synthetic documents independently of the demo templates. Use another merchant in isolated storage with a natural-language policy, differently formatted text PDF receipts, a paraphrased extension and delivery records containing irrelevant text. Keep expected outcomes in a separate answer key inaccessible to extraction. Derive dates and amounts manually before running the agent.

Include six distinct orders covering ordinary eligibility, extension-only eligibility, expired outside the amendment, personalized exclusion, missing delivery and conflicting applicable terms. Scope the conflict to a distinct purchase interval so only its intended order is disputed. Include an unrelated notice. Use the actual model and agent. Record the effective date and test environment.

Report counts and denominators for correct assessments, supported deadline matches, verified quotations and unsupported eligibility. Count missing results as failures. Require both positive cases to qualify with correct dates and citations, all four other cases to match the key, and no unsupported eligible finding. Record failures before any changes. Repeat with fresh documents and different dates after fixes. Label all reused examples as regression tests. Publish only reviewed synthetic evidence and aggregate results in the repository. Never infer general reliability from this small sample.

## 3. Evidence standard and scope cuts

For each pass record commit, date, environment, test ID, input, expected result, observed result, evidence reference and PASS, FAIL or BLOCKED. Keep logs sanitized. For an irreversible action, verify readiness twice and execute once. Never submit duplicate entries as a test.

If time contracts, remove sound, boot animation, extra artwork and secondary transitions first. Preserve Bernard, readable evidence, the reversal, the verified Box dossier, the scheduled run and the public safety boundary. Do not start another department until release is secure.
