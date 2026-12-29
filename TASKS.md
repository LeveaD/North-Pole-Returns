# SANTA.EXE | Delivery and verification

Phase 2C covers T03. Live testing awaits explicit free-plan confirmation and secure key setup. Gate A remains open for live platform verification. Historical results do not validate Bernard.

## P0 · Prove the agent and eligibility

- [x] T01 — Add an isolated Python simulation and headless challenge runner. Freeze geometry, actions and fixtures from [ARCHITECTURE.md](ARCHITECTURE.md). Verify an ordinary escape, reversal during a climb, supported survival and the same reversal after removing a supporting edge. Challenge incompatible sockets, slack rope, overload, duplicate inputs and changed resources. No network or rendering. See [T01 evidence](docs/verification.md#santaexe-t01).
- [x] T02 — Add a typed planner boundary and offline doubles. Reject malformed plans, stale revisions, missing resources and cycles without partial mutation. Prove a blocked world terminates safely. Capture validated actions and replay twice from clean state. Match final gameplay checksums. See [T02 evidence](docs/verification.md#santaexe-t02).
  - [x] Delay an offline reply. Reverse twice with distinct IDs and current revisions, then retry the first command. Expect two immediate physical resolutions, two revision increments, two debits and no tick or countdown change. Discard the original reply despite restored gravity. Verify one coalesced replan from the latest observation if needed, one in-flight request at most and a visible pause at the request limit.
  - [x] Challenge stale commands, exhausted interventions and a reply racing a reversal on the last tick. Verify serialized outcomes, no duplicate effects and no timeout while awaiting inference.
- [ ] T03 — After separate approval verify free-only account limits, model availability and server-side credential handling. Freeze ten basic scenarios before live trials. Measure first-response schema validity, physical success, latency, requests and tokens separately. Require at least eight structurally usable first responses and a real, physically effective model-proposed construction before major visual work. Keep every failure. If composition remains unreliable after simplification, test unranked design selection separately and narrow claims.
  - [x] Freeze [ten first trials and bounded episodes](backend/evaluation/baseline-v1.json) and verify the adapter, budget, interruption and experiment runner [offline](docs/verification.md#santaexe-t03).
  - [ ] Confirm the key's Free organization, model permission and quota. Run first trials and eligible episodes within 25 requests, 60,000 tokens and zero paid expenditure. Review every result including physical ablations before deciding whether to proceed.
- [ ] T04 — Add persistent memory and paired history trials using [DEMO.md](DEMO.md). Test restart, world isolation and deletion of a connection between inference and execution. Report whether memory influenced behavior. A schema pass alone proves no adaptation.
- [ ] T05 — Start platform validation as soon as separately authorized. Check Fly credits and costs before provisioning. Verify actual Sprite execution and one real connector operation early. For Box probe metadata and small file content separately, reject unsafe redirects, verify readback and reconcile an interrupted upload. If Box fails, investigate a supported connector and disclose the scope change. No verified connector means no eligibility claim.

## P1 · Make the result playable

- [ ] T06 — Build the cutaway after T03. Implement [DESIGN.md](DESIGN.md) and test touch, keyboard, reduced motion, slow responses and replay labels. If free orbit compromises readability, use a fixed isometric view.
- [ ] T07 — Verify two independent scheduled runs after authorization. Confirm each job advances the intended world only once while the browser is closed. Compare timestamps, run IDs and saved state after restart.
- [ ] T08 — Demonstrate Box transfer between two isolated worlds. Test one compatible import and one missing material. Check that a repeat import has no duplicate effect and hostile fields cannot become instructions. Without a verified transfer remove the network claim.
- [ ] T09 — Freeze the candidate, repeat the demo from clean state, inspect public artifacts and history for sensitive data and check signed-out access. Confirm current event rules and submission materials. Obtain approval before posting or submitting.

## P2 and P3

P2 includes alternative gravity axes, extra wearable meshes, optional PDF blueprints and isolated limited live visitor sessions after quota tests. P3 defers unrestricted physics, multiplayer, vector storage and additional game modes. Protect time for recording and final checks.

## Evidence record

Preserve the Dec 28 CLI inventory as historical evidence only. Recheck the target and Box grant before live use. Test scoped folder validation, pagination, incomplete listings, duplicates, lost authorization, interrupted transfers and overlapping or missed scheduled runs. Reject redirects and record only redacted results. Verify documented replay and recovery commands from clean state.

During implementation append task ID, timestamp, revision, environment, mode, fixture or seed, command, expected and actual result, first failure, corrective change, independent challenge, sanitized artifact reference and open risks to docs/verification.md. Mark unexecuted checks explicitly. Repeat both passes after fixes. Never publish secrets or raw provider output.
