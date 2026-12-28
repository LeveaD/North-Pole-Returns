# Product requirements | The North Pole Bureau of Financial Recovery

**Version 1.1 · 28 December 2026 · Hack-mas release specification**

## 1. Product decision

Build one personal agent for a shopper who has receipts in Box and little time to check merchant policies. Bernard, an exhausted government elf, investigates purchases while the shopper is away. When new evidence changes an earlier decision, the Appeals Court explains the reversal and prepares a return request for the shopper to review.

The signature moment is a previously expired purchase becoming eligible under a documented holiday exception. A second, excluded purchase stays excluded. Both decisions must be explainable from the same evidence.

**Primary competition objective:** the $1,000 Ugliest Sweater Award. Pursue the $1,500 Box award and overall prizes where eligible. Prize stacking and partner-specific conditions remain unconfirmed. The [event page](https://fly.io/hackmas/) governs eligibility. All acceptance tests below are internal release requirements.

## 2. User journeys and boundaries

- **Owner.** Places synthetic purchase documents in a dedicated Box account. Returns later to see which items need attention, what changed, why and what to do next. Opens a printable dossier and decides independently whether to contact the merchant.
- **Public judge.** Explores a sanitized copy of a real run without signing in. Can replay the evidence trail, inspect clauses and download the sample PDF. The replay is labeled and isolated from the owner's live service.
- **Release scope.** One owner, one Sprite, a Box connector, one configured fictional merchant per isolated run, USD, English text PDFs and TXT files. Support multiple orders with one item per order. Accept receipts, delivery confirmations, base policies and holiday amendments. Each order has an explicit identifier. Run the unfamiliar merchant evaluation in a separate database and Box folder pair. Merchant names and policy values are data.
- **Deferred.** OCR, multilingual documents, multi-item allocation, price adjustments, missing-refund reconciliation, live merchant lookup, sending messages, initiating returns and tracking actual settlement. No voice service, vector database or multi-agent framework.

## 3. Functional contract

| ID | Requirement | Observable acceptance condition |
|---|---|---|
| R01 | Discover Box evidence | A scheduled scan reads new or changed documents with the browser closed. Unchanged files incur no new model calls. |
| R02 | Identify purchases | Merchant and order ID group related files into one persistent case. Duplicates cannot increase the amount. Ambiguous files enter review. |
| R03 | Ground every decision | Each decisive fact links to a document revision, page or line and exact excerpt. Missing, contradictory or unsupported facts prevent a positive decision. |
| R04 | Apply policy consistently | Code applies exclusions, delivery-based windows and applicable extensions using merchant-local dates and integer cents. |
| R05 | Reopen automatically | Newly relevant evidence triggers reassessment of the same case, including expired cases. Preserve previous reasons and the changed clause. |
| R06 | Prioritize work | Show urgent eligible cases first, missing evidence separately, and the next action for every case. Display only eligible amounts as potentially recoverable. |
| R07 | Prepare paperwork | Generate one PDF per eligible decision revision, verify the Box upload and expose the receipt, cited reasoning, history and unsent draft. |
| R08 | Preserve owner control | No merchant contact, automatic submission or payment action. A local review is possible without sending anything. |
| R09 | Deliver the Bureau experience | The desktop and mobile interfaces support inspection, appeal history and PDF access with sound off and reduced motion. |
| R10 | Demonstrate safely | A public read-only replay uses only reviewed synthetic artifacts. Live data, credentials and mutation routes remain private. |
| R11 | Recover from failure | Restart, duplicate input, interrupted export and connector failure preserve history. Incomplete scans cannot certify freshness. |
| R12 | Prove and submit | Two independent rehearsals produce matching outcomes and one verified submission package. |
| R13 | Prove the cutoff matters | In the paired December test, the earlier purchase remains expired and the later purchase qualifies. Every reversal dossier contains a Decision Reversal Notice. |
| R14 | Test unfamiliar evidence | Publish a sanitized evaluation with first-run results, denominators and limitations. Require zero unsupported eligible outcomes and correct handling of the exclusion and conflict before release. |
| R15 | Let judges compare outcomes | Provide three labeled, captured alternatives for NP-101. Each includes the controlling language, reasoning and a path back to the actual recording. |

## 4. Decision vocabulary

Each case has exactly one assessment. Reopening is an event. Urgency and export progress are independent attributes. The Bureau assesses the documents supplied. Only a merchant can confirm a refund.

| Assessment | Meaning | Next action |
|---|---|---|
| SUSPENDED | Required facts are missing, contradictory or unsupported | Request the specific missing evidence or resolve the conflict |
| EXCLUDED | A verified exclusion applies | Show the exclusion and allow new evidence |
| EXPIRED | The last supported return date has passed | Show the calculation and watch for amendments |
| ELIGIBLE | The documented return window is open and applicable conditions are satisfied | Review the evidence and prepare a request |

An expired or excluded case can be reconsidered. Record a reversal only when an earlier adverse assessment changes to ELIGIBLE. Resolving missing evidence is a resumption. Never classify a generated draft as a merchant approval.

### Calculation rules

1. Use the merchant's time zone, America/Los_Angeles for this fixture. The delivery day is day zero. A 14-day window ends at the end of local day 14. Count calendar dates, including weekends.
2. Require known merchant, order, item, amount, personalization flag and applicable policy. An explicit unconditional exclusion can decide a case without delivery evidence. Otherwise require delivery and all inputs needed to test amendments. Suspend on unresolved conflicts.
3. A qualifying extension uses the later of the base deadline and stated extension. It cannot override an exclusion unless the policy explicitly changes it. Unsupported overrides require review.
4. An eligible case with zero or one calendar day left is urgent. Sort eligible cases by deadline ascending, then amount descending, then case ID. Follow with suspended, expired and excluded groups, sorted by case ID.
5. Sum the face value of distinct eligible items in cents. Label this **Potential return value**. Exclude uncertain and historical amounts. Never display a recovered-money counter. Show the last complete scan time and mark stale results.

## 5. Canonical acceptance scenario

Use a fixed test clock of **2026-12-28 12:00 America/Los_Angeles**. Production uses the actual clock. The merchant is fictional, **Tinsel Supply**. The source wording and stage sequence are in [DEMO.md](DEMO.md).

| Order | Item | Amount | Delivery | Before amendment | After amendment |
|---|---|---:|---|---|---|
| NP-101 | RGB Gaming Toaster | $249.99 | Dec 10 | EXPIRED since Dec 25 (deadline Dec 24) | ELIGIBLE through Jan 15, 2027 |
| NP-102 | Personalized Socks | $25.00 | Dec 10 | EXCLUDED | EXCLUDED |
| NP-103 | Bluetooth Banana | $49.00 | Missing | SUSPENDED | SUSPENDED |

Potential return value changes from **$0.00 to $249.99**. Exactly one new dossier appears. Repeating the same scan leaves the assessment history, PDF count and total unchanged. Separately supply delivery evidence for NP-103 to test resumption. Keep this separate from the recorded three-case result.

### Limits of the evidence

[DEMO.md](DEMO.md) defines a separate cutoff test and three public alternatives. In a valid but inapplicable amendment, retain the base result. Two directly conflicting applicable amendments of equal authority require review unless explicit precedence resolves them. Arrival order carries no authority. Suspend the affected case and withhold its current deadline, draft and potential value until resolved. Keep prior decisions inspectable.

The public exercise presents recorded results of the actual evaluator. It demonstrates the effect of changing evidence. The private scheduled run proves autonomy. Neither establishes support for arbitrary merchants.

## 6. Release decision

Ship only after the checks in [TASKS.md](TASKS.md) pass. A static animation alone cannot satisfy R01 or R05. Missing live integration must be disclosed as a blocker. Protect the scheduled investigation, appeals history, printable dossier and distinctive Bureau interface before adding any optional feature.

| Companion | Authority |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | Runtime, persistence, trust boundaries and failure behavior |
| [DESIGN.md](DESIGN.md) | Interface, interaction and accessibility |
| [TASKS.md](TASKS.md) | Dependency order, tests and release gates |
| [DEMO.md](DEMO.md) | Fixtures, rehearsal, recording and submission |
| [AGENTS.md](AGENTS.md) | Instructions for development agents |
