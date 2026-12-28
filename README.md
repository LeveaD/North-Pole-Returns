# The North Pole Bureau of Financial Recovery

Bernard, Employee 004, investigates synthetic purchases. The intended demonstration is an expired toaster return reopened by a holiday policy while the owner is away. Only the merchant can approve a return.

**Gate A remains open.** The T02 scaffold runs offline. No live investigation, verified Box export or public replay yet. Inference budget $0. See [Windows owner setup](docs/windows-setup.md), [platform validation](docs/platform.md), [evidence](docs/verification.md) and [release gates](TASKS.md).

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

The [health endpoint](http://127.0.0.1:8000/health) reports only process health. The React preview uses no backend data. The calendar tests use supplied facts, bypassing extraction. Scan, recovery and replay export commands are pending.

## Local platform checks

The tools tests above use Python 3.10 or later and simulate discovery and HTTP.

Generate an independent synthetic transport pair with [uv](https://docs.astral.sh/uv/) and Python 3.11. Choose a new private directory for each trial. If `.private/probe` already exists, use its prepared pair or substitute a fresh path throughout the runbook. The TXT binds the exact PDF bytes. Neither file is part of the recording.

```powershell
uv run --no-project --python 3.11 --with reportlab==5.2.0 python tools/t01.py prepare .private/probe
```

For the actual investigation use only the six files in [Stage A](fixtures/stage-a/) initially. Add [Stage B](fixtures/stage-b/) after closing the UI. Keep [resumption](fixtures/resumption/) out of that run. See [DEMO.md](DEMO.md) for wording and timing. Never upload the entire fixtures directory.

Keep runtime data outside the repository. Keep local probe inputs and logs in the ignored `.private/` directory. Never put credentials in a command, fixture, Git history or public capture.
