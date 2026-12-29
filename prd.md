# SANTA.EXE | Product requirements

**You control gravity. He learns to survive you.**

Bernard, North Pole employee #004, has been paid in cookies for years. His resignation was rejected. He intends to reach the chimney and retire somewhere warm. As containment officer, you can interfere or let him go.

## One playable challenge

Start with one virtual workshop, one elf and one exit. No camera, printer, physical cube or login for viewing. The owner can run live sessions. Visitors can inspect a labelled recording immediately. A limited live visitor mode depends on isolation and quota tests.

In the first playable version the player has three gravity reversals. Bernard has 24 simulation ticks to operate the hatch. These are tunable starting values. Pause the clock while awaiting inference. Allow a reversal during that wait. A successful hatch action on the final tick wins before timeout. Otherwise containment wins. A blocked plan is visible and can recover when the world changes. Service outages pause play and never award victory.

While Bernard is thinking, player commands remain active. Each accepted reversal immediately changes gravity, resolves physical consequences, advances the world revision once and spends one intervention, even if the command is retried. Waiting consumes no ticks. Discard outdated replies and let the LLM replan from the latest observation when needed. Combine repeated requests for replanning within fixed inference budgets.

A fresh challenge resets the workshop and equipment. The owner can keep experience or start with blank memory. Completed histories stay separate. Public visitors cannot alter the owner's world.

## What success looks like

| Requirement | Observable test |
|---|---|
| Agency | A real model selects a subgoal and component connections from observations. A different legal choice changes the world. |
| Consequence | Reverse gravity with and without a load-bearing connection. Measure displacement and whether the climb was interrupted. |
| Personal adaptation | Compare equivalent worlds with and without recorded disruptions. Report strategy frequencies and outcomes across all trials. |
| Functional sweater | Each load-bearing wearable connection is visible on Bernard. Disconnect it and rerun the same physical test. |
| Persistence | Restart the process and reproduce the same world and accepted decisions from stored events. |
| Sponsor integration | A real Sprite uses a genuine connector. For the Box demonstration one world imports another's tested design, checks local compatibility and records its result. |

The first fall and later successful defense are desirable outcomes. Permit early precautions, failed inventions, ordinary climbs and unexpected solutions. Never force a fall for the camera.

## Scope and priorities

Prove the headless agent first. Start with up and down gravity, one rail, a fixed eye, a steel patch, rope, hook, magnet and sweater sockets. Add an expressive 3D cutaway and two wearable effects after the proof. A native scheduled run should leave inspectable evidence of independent activity.

Prioritize the Ugliest Sweater creative award, then the Box partner demonstration. Avoid claims of model training, unlimited invention, guaranteed prizes or continuous execution. Defer six-axis physics, an extra game mode, unrestricted multiplayer, hunger, vector search and arbitrary generated meshes. See [TASKS.md](TASKS.md) for release decisions.
