# SANTA.EXE | Development instructions

Phase 1 · 29 December 2026 · Architecture D

Bernard is an autonomous elf trying to escape a virtual workshop. The player controls gravity. The model proposes a plan, the simulator decides its consequences, and the sweater shows what Bernard built. The prior financial recovery mission is retired. Preserve unrelated work, historical evidence and existing credential protections.

## Before editing

Read [prd.md](prd.md) for scope, [ARCHITECTURE.md](ARCHITECTURE.md) for contracts, [DESIGN.md](DESIGN.md) for presentation, [TASKS.md](TASKS.md) for authorization and tests, and [DEMO.md](DEMO.md) for claims. Inspect current changes and applicable instructions. Follow explicit user decisions. Flag conflicting requirements before relying on them. State the expected outcome and test for the earliest authorized task.

- Phase 1 covers these six specifications only. Later tasks require implementation authorization. Preserve the working tree, including untracked work. Never reset it to match a remote snapshot.
- Keep React, Vite and TypeScript separate from Python, FastAPI and SQLite. Start with a pure Python headless simulation. Keep model, storage, rendering and connector adapters independently testable. Use a separate simulation database. Leave legacy migrations and data intact.
- Never encode an escape sequence, response to a reversal count, winning recipe, fixture ID or preferred strategy into runtime code or model instructions. Reject impossible actions. Record blocked states honestly.
- In Architecture D the LLM owns strategic choices. During inference freeze ticks and countdown while accepting player commands. Apply each accepted intervention immediately and exactly once. Discard obsolete decisions and coalesce bounded replanning as specified in [ARCHITECTURE.md](ARCHITECTURE.md).
- Keep inference server-side. Treat model responses and imported data as untrusted. Use narrow typed actions and fixed destinations. Never expose secrets, signed URLs, raw provider responses, private memories, hidden reasoning or local databases in logs, Git or public artifacts.
- Paid inference budget is $0. No spend, OAuth, provisioning, real inference, scheduling, deployment, publication, push or submission without applicable authorization. Use offline doubles until authorized. Keep public replay separate from owner execution.
- Preserve Box redirect rejection and credential isolation. Never forward credentials to redirect targets. Keep account and world boundaries intact. Probe only approved synthetic resources.

## Verification and handoff

For every meaningful change run a focused correctness check and an independent challenge with a different input or failure path. Add a failing regression before fixing a defect where feasible. Freeze scenarios and prompts before evaluation. Preserve first failures, separate reruns, and regenerate affected evidence after changes. Never tune expected outcomes to pass.

During implementation record both passes in docs/verification.md using [TASKS.md](TASKS.md). Keep previous records as historical evidence. Document runnable commands only after testing them. Report actual checks, missing dependencies and next open task concisely. Before authorized publication inspect artifacts and repository history for sensitive content, confirm rules and verify public access. Perform irreversible actions once.
