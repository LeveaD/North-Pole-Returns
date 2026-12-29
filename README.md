# SANTA.EXE

## T03 offline evaluation

From `backend` run `.\.venv\Scripts\python.exe -m evaluation offline` for the frozen manifest and synthetic adapter check. Read the [experiment instructions](docs/t03.md) and [verification record](docs/verification.md#santaexe-t03) before any live use. Real inference remains pending.

## T02 offline planner boundary

From the repository root in PowerShell with the existing backend environment:

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m workshop.planner_demo
.\.venv\Scripts\python.exe -m workshop.planner_demo manual
.\.venv\Scripts\python.exe -m workshop.planner_demo contract
.\.venv\Scripts\python.exe -m unittest discover -s tests -p 'test_planner*.py'
.\.venv\Scripts\python.exe -m unittest discover -s tests
.\.venv\Scripts\python.exe -m mypy workshop tests/test_workshop.py tests/test_planner.py tests/test_planner_challenges.py
```

The demonstration uses fixed offline replies. Manual mode accepts one JSON plan per line or `quit` and freezes the transport clock while typing. Try `{"subgoal":"Look around","actions":[{"action":"inspect","target":"rail"}]}`. Review the [candidate instruction, observation and schema](docs/planner-contract.md). Recent entries contain revision, command, result and motion. Reversals after a climb count directly consecutive events.

Session assumes one serialized owner. Call dispatch only when needs_plan is true. A transport must enqueue without blocking, route replies by the original ticket and poll expire while idle. Advance at most one accepted action at a time. Player commands remain independent. A reset starts a new recording and invalidates prior tickets. Discard stale callbacks. Actions require an accepted plan. All records are in memory.

Defaults are 12 requests per session including resets, one retry, a 12-second deadline and pause on the third visit to the same physical state at plan boundaries, counting the initial state. World changes can release a blocked pause within the remaining request allowance. No provider, global billing guard or autonomous retry worker is enabled. Replay checks detect divergence against a retained record and do not authenticate untrusted evidence.

## T01 headless workshop

Run these PowerShell commands from the repository root with the existing Python 3.11 environment.

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m workshop.challenge tether
.\.venv\Scripts\python.exe -m workshop.challenge manual
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_workshop.py
.\.venv\Scripts\python.exe -m mypy workshop tests/test_workshop.py
```

Choose `escape`, `fall`, `tether`, `cut`, `magnet` or `timeout` for deterministic engineering fixtures. In manual mode enter one command per line. Try `take magnet`, `grip`, three separate `climb up` commands, `connect magnet.face steel`, `connect sweater.left magnet.back`, then `reverse`. Try `remove magnet` to cut the support. There is no AI, network or persistence. See [verification](docs/verification.md#santaexe-t01).

### Rail-1 assumptions

- The rail runs from floor 0 to ceiling 4. Each valid actor action costs one of 24 ticks. Use `grip` before climbing. Stay at hatch 3 for a full tick after arriving before using `open`. Invalid actions consume nothing.
- Parts start at the floor with reach 1. Inventory means owned, including installed parts. Loose owned parts travel with Bernard. Fixed assemblies stay at their anchor. Inspection reports visible object status at any distance.
- Ports are `sweater.left`, `sweater.right`, `hook.loop`, `hook.clip`, `rope.a`, `rope.b`, `magnet.back`, `magnet.face`, `eye` (2) and `steel` (3). Connections use either argument order. Use `disconnect A B` to undo an edge.
- The rope spans one unit and only resists motion away from its anchor when taut. Other joints have zero span. Steel contact resists both directions. Integer load is 2. Rope and sweater limits are 3, hook and magnet limits are 2. Each path must independently carry the full load. The first overloaded joint from the body breaks. Slack cannot arrest a fall. Overextension tears the body connection.
- A flip transfers support from the hands to equipment. Falling reaches the new boundary immediately. Impact records displacement without damage. Regrip explicitly. Each `reverse` or `remove PART` spends one of three interventions without ticking. Removal can take an available or owned component and all its incident edges.
- The caller serializes commands for a trusted local world and retains the returned immutable snapshot. Each actor step checks the expected revision. While paused, the caller withholds actor steps or passes `paused=True`. Interventions remain independent. Command IDs deduplicate interventions within that world. The local ID and owner are placeholders. No authentication, planner or automatic clock exists yet.

## Historical documentation — retired North Pole Bureau of Financial Recovery

Bernard, Employee 004, investigates synthetic purchases. The intended demonstration is an expired toaster return reopened by a holiday policy while the owner is away. Only the merchant can approve a return.

**Gate A remains open.** The offline investigation can reconstruct the fixture reversal and record the evidence in SQLite. No live investigation, verified Box export or public replay yet. Inference budget $0. See [Windows owner setup](docs/windows-setup.md), [platform validation](docs/platform.md), [evidence](docs/verification.md) and [release gates](TASKS.md).

## Windows development setup

From the repository root in PowerShell use uv, Python 3.11 and Node 22.17.1 with npm 10.9.2 (tested versions). First installation may download public packages. The tests, build and migrations need no provider accounts. No application configuration is loaded. [Private configuration example](backend/.env.example) reserves the owner settings for a future deployment.

```powershell
Push-Location backend
uv sync --locked --python 3.11
Pop-Location
Push-Location web
npm.cmd ci --ignore-scripts --no-audit --no-fund
Pop-Location
```

For a cached install add `--offline` to both commands. Run the following checks after installation. Stop on any failure. Test databases use temporary directories.

```powershell
python -m unittest discover -s tools -v
Push-Location backend
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m mypy
Pop-Location
Push-Location web
npm.cmd run build
Pop-Location
```

For a local database choose a private directory outside the repository. Repeating the command reopens the same schema. The API does not open it automatically.

```powershell
$data = Join-Path $env:LOCALAPPDATA 'NorthPoleBureau\offline'
Push-Location backend
.\.venv\Scripts\python.exe -m bureau.storage --data-dir $data
Pop-Location
```

To inspect the development scaffold, run these in separate PowerShell terminals starting from the root. Stop each with Ctrl+C.

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m uvicorn bureau.api:app --host 127.0.0.1 --port 8000
```

```powershell
Set-Location web
npm.cmd run dev
```

The [health endpoint](http://127.0.0.1:8000/health) reports only process health. The React preview uses no backend data. Live scan, Box recovery and replay export commands are pending.

## Run the offline fixture investigation

Use the following PowerShell commands from the repository root after installation. Each invocation reads the entire current input set. Include both Stage A and Stage B when adding the amendment. Omitting a folder withdraws its documents on a complete scan. Stop on any error.

```powershell
$trial = Join-Path $env:TEMP ('bureau-'+[guid]::NewGuid().ToString('N'))
Push-Location backend
$python = '.\.venv\Scripts\python.exe'
$common = @('--data-dir',$trial,'--as-of','2026-12-28','--merchant','Tinsel Supply','--zone','America/Los_Angeles','--inbox','../fixtures/stage-a')
& $python -m offline.scan @common
& $python -m offline.scan @common --inbox ../fixtures/stage-b
& $python -m offline.scan @common --inbox ../fixtures/stage-b
Pop-Location
```

Expected potential return value in USD cents is 0, then 24,999, then 24,999 with zero new extractions. The first eligible decision queues a **pending** dossier. No PDF is generated or uploaded. To exercise resumption separately, use a fresh trial and append `--inbox ../fixtures/resumption` to the last scan. Expect 29,899 cents.

The local reader accepts only the narrow English formats represented in the fixtures. It parses UTF-8 text and text PDFs with one statement per line. Unrecognized wording, invalid files or an incomplete inventory make the scan stale and withhold the total. Supply corrected evidence and repeat the full scan in the same trial. The next scan marks a previously unfinished run interrupted. Use a new trial for a different merchant or time zone.

The private database is `$trial\offline\bureau.sqlite3`. The local adapter uses unique filenames as synthetic source IDs and content hashes as revisions. It records the explicit evaluation date separately from UTC execution times. It never invokes Box, a model or a scheduler. The separate [decision engine](backend/bureau/policy.py) takes normalized cited evidence. Evaluate unfamiliar documents only under the [independent protocol](TASKS.md) after the evaluator is frozen.

## Local platform checks

The tools tests above use Python 3.10 or later and simulate discovery and HTTP.

Generate an independent synthetic transport pair with [uv](https://docs.astral.sh/uv/) and Python 3.11. Choose a new private directory for each trial. If `.private/probe` already exists, use its prepared pair or substitute a fresh path throughout the runbook. The TXT binds the exact PDF bytes. Neither file is part of the recording.

```powershell
uv run --no-project --python 3.11 --with reportlab==5.2.0 python tools/t01.py prepare .private/probe
```

For the actual investigation use only the six files in [Stage A](fixtures/stage-a/) initially. Add [Stage B](fixtures/stage-b/) after closing the UI. Keep [resumption](fixtures/resumption/) out of that run. See [DEMO.md](DEMO.md) for wording and timing. Never upload the entire fixtures directory.

Keep runtime data outside the repository. Keep local probe inputs and logs in the ignored `.private/` directory. Never put credentials in a command, fixture, Git history or public capture.
