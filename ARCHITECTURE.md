# SANTA.EXE | Architecture D

## Authority and execution

React, Vite and TypeScript render snapshots in a Three.js cutaway. FastAPI accepts typed player commands and returns versioned world snapshots and event deltas. Python owns the simulation. SQLite stores each world's state and journal. The same finite step function runs headlessly, under HTTP and in a scheduled Sprite command. No browser is required for a step.

A world has an opaque ID, owner scope, revision, tick, rules version, seed, gravity, intervention budget, actor position, inventory, attachment graph, exit status and active plan. Authenticate ownership separately from the world ID. Bind commands to unique IDs. Apply a command once in a transaction conditional on the expected revision. Commit events and snapshot together. Deduplicate scheduled run IDs and serialize writers per world.

## First physical model

Use discrete rail positions 0 through 4. Start on the floor at 0. The hatch is at 3 and ceiling at 4. A climb advances one adjacent position along the rail. Opening the hatch requires a separate action at 3, an intact grip or valid support and an unbroken tick at that position. Simply hitting the ceiling cannot open it.

## Commands during inference

Process player commands independently of the simulation clock, including during inference. Freeze simulation ticks and the gameplay countdown throughout inference waits and replanning delays. Never catch up elapsed ticks afterward. Serialize commands, tick steps and plan acceptance. Check command identity before the expected revision so a retry of the same command returns its recorded result. Reject conflicting ID reuse, stale new commands and interventions beyond the remaining budget without mutation.

For each accepted intervention immediately update the authoritative state, resolve support, displacement and impact, invalidate affected actions, debit one intervention and increment the world revision once in the same transaction. Publish the resulting events in revision order even when several share one tick. An intervention never advances the tick or satisfies the hatch dwell requirement. Revalidate the next action before advancing play.

Discard any response whose revision or plan ID is obsolete at acceptance, even if gravity has flipped back. Keep at most one request in flight per world and one pending replan. Coalesce requests for replanning only, preserving every accepted intervention. Once the request finishes or times out, give Bernard a fresh observation of the latest revision if a new decision is needed. Count stale requests, retries and replans against finite session and global limits. Never reset limits on interference. Pause visibly when exhausted.

## Gravity and support

A gravity flip breaks an unsupported grip. A free actor moves to the new boundary, records distance and impact, loses climb progress and cancels the affected plan. A restrained actor stays if the load path holds. Once settled the actor can grip the rail again. Normal steady gravity permits ordinary rail climbing. Test both directions.

Use typed sockets and a small acyclic attachment graph. Each edge joins free compatible endpoints within reach. Enforce ownership, length, load limits and availability. The fixture defines coordinates, reach and capacities in integer units. Include an eye and steel patch within reach at the hatch. Hooks engage eyes, magnets contact steel, rope transmits tension only when taut and opposing displacement, and sweater sockets carry equipment. A body is restrained only by a continuous compatible path to a fixed surface that resists the current displacement and carries the load. Determine this from geometry and component properties. A worn item alone conveys no immunity. Reject invalid edits atomically. Recompute support after removal, overload or reversal.

## Agent contract

On startup, completion, relevant interference, failed action or scheduled wake, build a compact observation containing the goal, available IDs, socket types, geometry, limits, recent outcomes and bounded relevant memory. Use factual counts of reversals during climbs. Omit test labels, solutions, private reasoning and other owners' histories.

Groq is the candidate planner, subject to free-account validation. Request a typed subgoal, one to four ordered actions and an optional short public summary. Begin with inspect, take, connect, disconnect, grip, climb, open and wait. Each verb has a closed argument schema. The model chooses components and endpoints. The validator may check feasibility but cannot silently replace a choice. No shell, filesystem, arbitrary URL or code tools.

Release database locks before inference. Bind requests to world revision and plan ID. Discard stale responses. Validate the whole proposed sequence on a copy, then recheck each action before execution. Advance the expected revision after each own step. Interrupt on relevant external change. Reject unknown IDs, invented inventory and excess actions. Return bounded error codes for one optional retry within budget. On repeated failure or no progress pause with a visible reason.

Enforce server-side request, token, concurrency and time limits before dispatch. Deny calls on uncertain billing or exhausted quotas. Separate offline fixtures, recorded playback, live model operation and the fallback where the model selects among unranked feasible arrangements. Label that fallback as design selection.

## Evidence and exchange

Persist ordered player inputs, accepted actions, outcome codes, revision, tick, relevant memory deltas, rules version and imported design snapshots. Replay without network access from a fixed initial state. Compare canonical gameplay checksums excluding wall time and provider latency. Save sanitized model metadata and measured usage separately.

Use a scoped Box folder through the Sprite connector. Export a versioned design ID, component roles, typed edges, physical requirements, trial conditions and measured result. Exclude free text and private identity. Cap documents at 16 KiB, eight components and seven edges for the first version. Reject unknown fields, links, cycles and incompatible versions. Map roles to local inventory, test on a copy and let the model decide whether to adopt. Deduplicate by origin, design ID and revision. Reconcile uncertain uploads before retry. Never follow unverified redirects or log signed locations. PDF output is optional.

Verify scheduled execution on the actual Sprite with a closed browser and independent timestamps. Persistence alone proves only recovery. Connector transfer, schedule reliability, Groq access, credits and quotas remain unverified. See [TASKS.md](TASKS.md).
