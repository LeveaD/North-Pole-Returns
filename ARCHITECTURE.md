# Architecture | The North Pole Bureau of Financial Recovery

**Version 1.1 · 28 December 2026 · Implementation contract**

[prd.md](prd.md) owns policy semantics. [TASKS.md](TASKS.md) defines the verification gates. This document specifies a proposed deployment. Platform access, model availability and the actual build remain to be tested.

## 1. Runtime and trust boundaries

| Component | Responsibility | Boundary |
|---|---|---|
| React, Vite, TypeScript | Render the Bureau desktop, case views and evidence | Browser receives view data only |
| FastAPI on Sprites 2 | Serve private owner UI and read-only owner API | Restrict to operator access through a verified private route or authenticated tunnel |
| Scheduled Python process | Run a finite investigation on the same Sprite | Shares application library and persistent storage with FastAPI |
| Box connector | List, download and export through the Sprites gateway | Dedicated synthetic account with a grant limited to this Sprite |
| PyMuPDF and text reader | Extract page text or numbered lines | Reject unsupported or oversized input before model processing |
| Structured-output model | Identify document type, candidate facts, applicability and quoted evidence | No direct credentials, browsing, shell, arbitrary tools or write authority |
| Python rules and SQLite | Verify facts, compute decisions, preserve history and queue exports | Sole authority for case state and totals |
| ReportLab | Render a revision-specific PDF | Escaped text and local assets only |
| Public static deployment | Serve a reviewed synthetic snapshot, sample PDF and replay | Separate build without network access to the owner API or Box |

**Data flow.** Box Inbox → scheduled scan → validated evidence → rules → SQLite transaction → PDF export queue → Box Dossiers. The owner reads committed snapshots. A deliberate, reviewed snapshot export supplies the public build. Use a separate deployment origin for that build. The personal agent itself must run on Fly.io Sprites.

## 2. Deployment contract

- Use a persistent directory outside the repository for SQLite, bounded staging files and pending PDF bytes. Set restrictive filesystem permissions. Test persistence after sleep and process restart.
- Configure the Box connection in Fly, disable broad Sprite access and grant only the intended Sprite. Resolve the connected Box instance and its gateway base URL through Sprite connector discovery. Verify the actual available operations using the dashboard example. Never embed OAuth tokens in the Sprite, browser or repository.
- Box grants broad account access. Use separate Inbox and Dossiers folder IDs and enforce them inside the adapter. List only direct Inbox files with pagination. Never ingest Dossiers or follow file-provided links. Limit writes to creating folders below Dossiers and uploading matching PDFs. No deletion or sharing changes.
- Use native Sprites 2 command automations. Initial schedule is every 15 minutes in UTC. Temporarily use every minute for rehearsals if quotas allow. Restore the normal schedule or pause after judging. Use an absolute executable path, explicit working directory and the same data path as FastAPI. Verify configuration from the scheduled process itself.
- Select a model with schema-constrained responses after a three-document extraction trial. Prefer a supported inference connector. Otherwise use an approved server-side secret mechanism. A coding assistant subscription does not establish runtime API access. Budget and validate actual inference before committing to a provider.

| Proposed configuration key | Expected value or validation |
|---|---|
| BUREAU_MODE | owner or replay, selected at build or startup. Reject unknown modes |
| DATA_DIR | Absolute private persistent path, owner only |
| BOX_INBOX_ID, BOX_DOSSIERS_ID | Distinct validated folder IDs, owner only |
| MODEL_ID | Approved runtime model identifier, owner only |
| MERCHANT_TZ | America/Los_Angeles for Tinsel Supply |
| PUBLIC_SNAPSHOT | Relative asset path inside the replay bundle, replay only |

Fail closed on invalid owner configuration. The static replay must never fall back to the owner API. Keep the deterministic clock injectable only in tests and explicitly labeled offline fixtures.

## 3. Investigation algorithm

1. Acquire a nonblocking OS file lock in DATA_DIR. All scheduled and operator scans use this same lock. Record an overlap as skipped. On restart mark unfinished runs interrupted. Reconcile pending exports after the next complete inventory and before creating remote files.
2. List all Inbox pages. Compare source IDs, revisions and content hashes. Download changed bytes through the connector. Cap at 5 MiB per file, 10 PDF pages, 40,000 extracted characters and 50 files per scan. Reject overflow visibly. Never silently truncate policy evidence.
3. Accept UTF-8 TXT and parseable text PDFs only. Validate file signatures and extension, enforce parsing time and memory bounds, and reject encrypted, blank, scanned or malformed inputs. Treat all text as untrusted evidence. Flag unsupported documents for human review.
4. Reuse verified extraction for identical bytes and extraction schema version. Preserve every source reference. For new content, request typed facts with verbatim citations. Validate types, merchant, identifiers, nonnegative integer cents, ISO dates, booleans, document identity and quoted spans against source text. Verify normalized values against cited text. Reject invented clauses. Never infer a negative personalization flag from silence.
5. Join by exact normalized merchant and order ID. Associate a policy by merchant and explicit applicability. A receipt anchors the case. Hold unmatched confirmations for later matching. Ambiguous matches go to review. Duplicate receipts cannot create new cases. Conflicting active facts suspend the affected case.
6. Use current validated revisions for decisions and retain superseded evidence for audit. A replacement or withdrawal invalidates dependent facts. Confirm removals only from a complete listing. Suspend an existing case whose receipt disappears. Never continue relying silently on withdrawn evidence.
7. Reevaluate affected cases, all relevant cases after a policy change, and time-sensitive cases on each local date change. Apply [prd.md](prd.md) in order. Compute deadlines and amounts in code. The model cannot set eligibility. An unsupported clause affecting the outcome requires review.
8. In one transaction commit the complete scan, evidence links, changed assessments, dated events and any pending export. Avoid network calls inside the transaction. On incomplete inventory or unassignable potentially relevant evidence, mark the scan stale, retain the last complete snapshot and block new dossiers until resolved.
9. Process pending exports under the same lock. Recheck that each revision remains current and eligible. Cancel obsolete jobs. Refresh the owner view from committed data. Record run counts, duration and redacted errors.

### Reassessment invariants

- A decision fingerprint covers normalized material facts, governing source revisions, applicable clauses, result, deadline and rules version. Exclude scan time, file listing order and cosmetic changes to presentation. Equivalent duplicate sources reuse the original canonical evidence when still present.
- Compare against the **latest** fingerprint only. An unchanged result creates no new decision or export. A return to a previously seen state after an intervening change is a new revision.
- Record a new decision when material evidence changes. Record a reopening when a previously decided case is reconsidered, or a resumption when missing evidence resolves a suspension. Link the previous decision and show a field-level explanation. A clock-only expiry is a dated transition, never an appeal.
- Derive urgency at read time from the local date. If a snapshot predates the current local date, label it stale until refreshed. Suppress active totals and recommendations when stale. Retain historical facts with their timestamps.

## 4. Persistent records

Enable foreign keys, use migrations and short transactions, and configure a bounded busy timeout. Use UTC instants for audit events and local dates for policy facts. Keep one writer at a time.

| Table | Essential fields and constraints |
|---|---|
| runs | run_id, started_at, finished_at, trigger, outcome, counts, error_code |
| sources | source_id, box_file_id, revision, digest, kind, active, parse_status. Unique file and revision pair |
| facts | fact_id, source_id, field, typed_value, page_or_line, quote, validation_status, schema_version |
| cases | case_id, merchant, order_id, current_revision. Unique merchant and order pair |
| decisions | case_id, revision, fingerprint, assessment, deadline, amount_cents, rationale, rules_version, run_id. Composite primary key on case and revision |
| decision_facts | case_id, revision, fact_id, role. Preserve supporting and conflicting evidence |
| events | event_id, case_id, run_id, timestamp, event_type, previous_revision, new_revision, reason |
| exports | case_id, revision, status, digest, local_path, box_file_id, attempts, error_code. One row per case and revision |

Include a private review queue for unassigned sources with their rejection reason in the owner summary. Keep cited excerpts and immutable assessment snapshots even after a document changes. Never expose private paths or raw Box response metadata in view data.

## 5. PDF and retry contract

For each current ELIGIBLE revision create **Dossiers/{order_id}/{order_id}-r{revision}.pdf** using validated safe identifiers. Include the fields in [DESIGN.md](DESIGN.md). Render once and reuse identical staged bytes on retry. Track PENDING, VERIFIED, FAILED and SUPERSEDED separately from case assessment.

Before retrying an uncertain upload, look up the deterministic destination. Verify a matching remote file by downloading and comparing its digest. If a different file occupies that path, stop and report a conflict. Never overwrite blindly. Mark VERIFIED only after byte verification. Retain old verified dossiers as dated historical records. The owner interface only promotes the current eligible revision.

| Failure | Required response |
|---|---|
| Gateway revoked or unavailable | Mark stale, show last success, request reconnection for authorization errors |
| Timeout, 429 or temporary server error | Honor retry guidance, limit to three attempts per run with backoff and resume on a future scan |
| Invalid model response | Retry once with validation feedback, then suspend affected case or mark unassignable input stale |
| Parser exceeds limits | Quarantine with a reason and request a supported replacement |
| Upload succeeds but response is lost | Reconcile remote bytes before any further upload |
| Disk full or transaction interrupted | Roll back incomplete writes, report degraded health and reconcile on restart |

## 6. Read interfaces and privacy

| Private GET route | Contract |
|---|---|
| /api/summary | Last complete run, freshness, urgency counts and nullable potential_total_cents |
| /api/cases | Ordered case summaries with ID, item, assessment, deadline, amount_cents and next action |
| /api/cases/{id} | Current assessment, supporting facts, history, revision and current export status |
| /api/cases/{id}/dossier | Current verified eligible PDF only. Return 409 if stale or unavailable |
| /health | Minimal process status without evidence, identifiers or configuration |

Use 404 for unknown cases. Do not expose scan, upload, arbitrary URL fetch or merchant action endpoints. Operator actions run through a private command. Serve public replay data from a separate allowlisted serialization of the same view shapes. Use local sample assets, strip filenames containing private identifiers, provider IDs, signed URLs and logs. Disable public uploads. Verify the built bundle and network trace in a clean browser.

### Evidence comparison and public capture

Represent amendments as a typed effective purchase interval, deadline floor, rule type, retained conditions, authority and exact source spans. Resolve authority from explicit evidence. Compare overlapping, applicable rules before selecting a deadline. Divergent floors for the same obligation at equal authority with no precedence are a conflict. Store both citations and a review reason. A valid out-of-range amendment has no effect. Preserve the scan trace even when the decision fingerprint stays unchanged.

For a reversal include the prior and current assessment IDs, dates, governing text and delta in the existing export transaction. A resumption must never receive a reversal notice. Reuse the staged PDF on retry.

Generate the three alternative snapshots and the two-order comparison in isolated fixture runs through the production Python evaluator. Each snapshot contains a public scenario key, evaluation date, sanitized inputs and excerpts, prior and resulting assessments, explanation, supported deadline or null, and potential cents. For a nonqualifying order the contribution is zero. Export only reviewed fields. Bind the build to the tested evaluator revision and reject missing snapshots or mismatches against the expected table. Keep the recorded live workflow in a separate asset group.

The browser reads these static assets by key. It holds the selected key and optional prediction in memory. Never recompute eligibility in TypeScript, accept arbitrary paths, expose a live endpoint or label fixture evaluation as a scheduled run. A missing asset produces an unavailable message. Reset clears the selection and restores the recorded case.

## 7. Platform references

Reviewed 28 December 2026. Confirm behavior in the target organization before release.

- [Sprites 2 automations](https://docs.fly.io/sprites/sprites-2/automations) covers scheduling, command timeouts and missed runs.
- [Sprites 2 connectors](https://docs.fly.io/sprites/sprites-2/connectors) covers discovery and gateway access.
- [Fly.io ecosystem](https://fly.io/sprites/ecosystem/) documents Box permissions and transfer limits.
- [Hack-mas](https://fly.io/hackmas/) defines the platform and submission requirements.
