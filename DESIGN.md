# Design specification | The North Pole Bureau of Financial Recovery

**Version 1.1 · 28 December 2026 · Interface and document standards**

## 1. Art direction

A Windows 98 municipal office has been requisitioned for Christmas returns. It has one overworked elf, one dot-matrix printer and an Appeals Court. Tackiness belongs in the wool wallpaper, chrome, stamps and dialogue. Evidence, dates and amounts stay legible. Use original pixel art and CSS patterns. Do not reproduce proprietary operating-system assets.

**The first glance should answer three questions.** What happened to my purchase? How much is at stake? What should I do next?

## 2. Layout

### Desktop, 1024 px and wider

Use a repeating pine-and-cream knitted background. Center a beveled application window with a maximum width of 1280 px and a minimum outer margin of 16 px. A narrow title bar carries the full Bureau name, an original seal and an unmistakable Live owner or Recorded replay badge. Decorative window controls must look decorative or have working actions.

| Region | Contents | Interaction |
|---|---|---|
| Status strip | Last complete scan, merchant-local time, potential return value | Explain the calculation and any stale state |
| Left filing cabinet, 30% | Ordered case list with selected row, item, amount and text assessment | Select a case without losing scroll position |
| Center desk, flexible | Case number, receipt, assessment stamp, actual deadline, calculation and next action | Open evidence, history or verified dossier |
| Right clerk panel, 240 px | Bernard, short explanation and latest material change | Open Appeals Court when a decision changes |
| Bottom taskbar | Inbox, case history, sound control and help | All controls operate by keyboard |

At widths below 1200 px move Bernard into the desk header. From 720 to 1023 px use a two-column list and desk. Below 720 px use a single-column queue → case → evidence flow with a persistent Back action and restored focus. No desktop scaled down into a phone. At 360 px, wrap long excerpts and stack labels above values.

### Visual tokens

| Role | Value | Use |
|---|---|---|
| Pine | #093D31 | Wallpaper and dark panels with white text |
| Cranberry | #8A1538 | Adverse stamp and alerts on paper |
| Evergreen | #135B38 | Eligible stamp on paper |
| Office navy | #102963 | White title text and selected rows |
| Paper | #FFF9E8 | Evidence and print preview |
| Chrome | #C0C0C0 | Raised panels with dark text |
| Ink | #161616 | Body text and outlines |
| Brass | #FFD461 | Attention marker with dark text |
| Bevel | #FFFFFF and #494949 | 2 px raised or inset edges |

Use system sans-serif for controls and body, Courier New or monospace for case IDs and calculations, and Comic Sans MS with a cursive fallback only for Bernard's notes. Body 16 px, metadata at least 14 px, primary amounts 28–36 px with tabular numerals. Use a 4 px spacing grid, 12–16 px panel padding and 44 px touch targets. Customize 98.css selectively. Keep semantic HTML controls.

## 3. Case interaction contract

Use the assessment names from [prd.md](prd.md). Never derive a decision from color, animation state or a client-side guess.

| Assessment | Stamp | Required explanation | Primary action |
|---|---|---|---|
| SUSPENDED | INVESTIGATION SUSPENDED | Name each missing or conflicting fact | View required evidence |
| EXCLUDED | EXCLUSION APPLIES | Show the exact exclusion and matched item fact | Inspect exclusion |
| EXPIRED | WINDOW EXPIRED | Show delivery date, rule and elapsed deadline | Inspect calculation |
| ELIGIBLE | RETURN WINDOW OPEN | Show the applicable deadline and potential value | Review dossier when verified |

**Appeals Court.** Place the old and new decisions side by side on desktop and in chronological order on mobile. Preserve the old stamp with its date. Emphasize the changed clause, show the earlier calculation and highlight the revised deadline. Apply DECISION OVERTURNED only to an evidenced adverse-to-eligible reversal. A suspended case receives INVESTIGATION RESUMED. Neither stamp represents merchant approval.

**Evidence drawer.** Each fact opens the source title, revision, page or line, verbatim quote and normalized value. Include the base policy even after an amendment. Label conflicting evidence explicitly. Escape all source text. Close with Escape, trap focus in modal views and return focus to the opener.

**Replay controls.** Show “Recorded replay · Synthetic documents” at all times. Provide Before amendment, After amendment, Inspect evidence and Download sample PDF. Switch between captured snapshots without simulating a live scan. Route every action to local reviewed assets. Owner-only controls stay absent.

## 4. Exceptional states

- **First scan.** Explain the Inbox and show “Awaiting first investigation.” An unknown total appears as unavailable.
- **Empty successful scan.** Show zero cases and $0.00 with the scan timestamp.
- **Stale or inaccessible Box.** Show the last successful timestamp, stale banner and corrective action. Suppress active totals, eligibility actions and current downloads. Preserve history.
- **Export pending or failed.** Show the decision immediately, with separate printer status and the next retry. Never imply a file was saved before verification.
- **Urgent.** Display “Due today” or “Due tomorrow” with the absolute deadline and merchant time zone. Never use a countdown based on the viewer's location.
- **Reduced motion or sound off.** Every transition remains understandable using text alone.

## 5. Character and motion

Bernard, Employee 004, is an original pixel-art clerk with a loose tie, pointed cap and stamp pad. Draw idle, reading, concerned and triumphant poses. Match his expression to committed events. Never put jokes inside evidence quotations or the merchant draft.

| Event | Motion budget | Example line |
|---|---|---|
| Case opened | Drawer slides 180 ms | “A toaster with gaming lights. I have questions.” |
| Evidence missing | File tab lifts 160 ms | “The Department refuses to manufacture a delivery date.” |
| Decision reversed | Stamp lands once in 320 ms | “The Department regrets being temporarily incorrect.” |
| Export verified | Paper advances for up to 700 ms | “One verified copy. Three ceremonial stamps.” |

No artificial waiting, autoplay audio, continuous flashing or blocking boot sequence. Default sound off. Respect reduced motion. Use visible focus rings, textual status labels and polite announcements for updates. Verify normal text contrast of at least 4.5:1, large text at least 3:1, keyboard navigation, 200% zoom and a grayscale print preview.

### Bernard at the Appeals Court

Anchor the joke in real case events. When a conflict is detected, Bernard raises two contradictory slips and asks “Which memo outranks the other?” For an upheld expiry he points to the cutoff. On reversal he reluctantly signs a correction slip marked “The Department admits a clerical embarrassment.” Preserve the old stamp and its date. Use the existing reversal timing. With reduced motion, show the final poses and text immediately. Never display the verified printer sequence before confirmation.

### Bureau Entrance Examination

Offer “Challenge Bernard” beside the replay. Show “Recorded test cases · Synthetic documents” throughout the exercise. Present three keyboard-operable envelopes. Opening one shows the new evidence first. Offer an optional prediction and a “Reveal finding” button. Show the prior and revised outcomes, controlling excerpts, date calculation or explicit conflict, then “Compare one day apart” and “Return to replay”. Move focus to the result heading and restore it to the trigger on return. Stack comparison rows on narrow screens. Each answer must make sense without color, audio or animation. Keep the recording and its total unchanged.

## 6. Dossier layout

Generate a readable A4 portrait PDF with 18 mm margins, embedded or reliably supported fonts, 11 pt body text, page numbers, order ID and revision on every page. Wrap long excerpts and repeat table headers. Keep cited passages beside their source references. Never clip or silently omit text.

1. **Cover.** Bureau seal, “Synthetic demonstration · Draft only”, item, amount, case ID, assessment date, latest deadline and proposed next action.
2. **Evidence record.** Receipt details, delivery evidence, source revisions, excerpts, rule arithmetic and any unresolved limitations. Include the receipt text needed to verify the purchase.
3. **History.** Dated assessments and reasons for any change. Mark historical findings clearly. For reversals, title this section “Decision Reversal Notice”. Pair prior and new assessments, revision IDs, dates and deadlines with the exact amendment excerpt and a plain-language explanation of why it applies. Keep the notice inside this PDF.
4. **Unsent request.** A concise professional request for merchant review. No fictional authorization, guaranteed refund, signature or automated delivery.

Check the real output on screen and in grayscale. Follow [DEMO.md](DEMO.md) for the exact fixture and [TASKS.md](TASKS.md) for acceptance tests.
