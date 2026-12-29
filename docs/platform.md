# T01 · Platform validation

[Verification status](verification.md) · [Architecture](../ARCHITECTURE.md) · [Test plan](../TASKS.md)

## Access and isolation

Start with the [owner's Windows setup](windows-setup.md). On Dec 28 the CLI authenticated successfully. Read-only inspection found one organization and zero Sprites. The owner reported creating a dedicated synthetic Box account. No grant or target has been verified. The commands below remain unexecuted against a target. No paid usage is approved and the inference budget is $0. Even discovery or exec can involve runtime usage. Keep Gate A open.

Use only an approved organization and dedicated Sprite. Review any cost before provisioning or enabling a schedule. Set PowerShell variables `$fly` to the CLI path (locally `.\.local\flyctl\flyctl.exe`), `$org` to the organization slug and `$sprite` to the target. Keep outputs private.

```powershell
Set-Location -LiteralPath $repo
& $fly sprites info -o $org $sprite
& $fly sprites exec -o $org -s $sprite --no-port-forward -- which python3 sprite-env
& $fly sprites exec -o $org -s $sprite --no-port-forward -- python3 --version
$discovery = & $fly sprites connectors find box -o $org -s $sprite --json | ConvertFrom-Json
if ($LASTEXITCODE -or $discovery.match -ne 'connected') { throw 'Check the synthetic Box grant.' }
```

Confirm Python 3.10+ and inspect the target's instructions. In the Fly dashboard verify that only this Sprite matches the grant, including any prefix or label matches. Disable blanket access. [Fly's Box connector](https://fly.io/sprites/ecosystem/) has account-wide read/write reach. Use a synthetic account with no real purchases. Check the selected account, candidates, access policy and example request paths using [Sprites discovery](https://docs.fly.io/sprites/sprites-2/connectors). Run the dashboard read example privately. Never log provider responses or include authorization headers.

## Download redirect investigation · 28 December 2026

[Box's content API](https://developer.box.com/reference/get-files-id-content) can return 302 to a client that does not follow redirects. [Fly announces Box downloads](https://fly.io/changelog/more-sprites-connectors-nebius-box-and-nscale/) and documents the gateway and transfer limits. The public material reviewed does not specify whether the gateway follows, rewrites, rejects or passes through a content redirect. No target observation or public Box gateway implementation was available to settle this. A [community report](https://community.fly.io/t/box-connector-enable-file-upload-and-version-endpoints/29168) also describes an upload path that differs from the direct API. Verify both routes against the actual connector. Mock paths have no authority.

Use only the discovered, pinned gateway. Keep redirects disabled. Do not read, print, store or follow Location, forward authorization, use a direct Box token, log response headers, or fall back to a signed download URL. Record only the operation, numeric status, byte comparison, UTC time and a redacted run reference. A 200 with matching bytes establishes the client-visible behavior for that input. It cannot establish which upstream hops the gateway performed.

## One isolated transfer

1. [Prepare](../README.md) a fresh pair locally. In a separate Box test folder outside both demo folders place only the unchanged `probe.txt`. Use a non-root folder. Keep the PDF local until the probe uploads it.
2. Create `.private/probe/config.json` beside the pair using the fields below. Use strings for IDs. Pin the credential-free gateway URL from the checked connection. Verify the exact relative routes using the dashboard before writing. The [Box folder](https://developer.box.com/reference/post-folders), [multipart upload](https://developer.box.com/reference/post-files-content) and [file download](https://developer.box.com/reference/get-files-id-content) contracts inform the mock. Fly routing still needs confirmation.

| Field | Value |
|---|---|
| gateway | Exact discovered gateway base, without query or fragment |
| api_prefix | Confirmed relative prefix before /files or /folders, empty if already in the base |
| upload_path | Confirmed relative upload path including /files/content |
| folder_id | ID of the isolated parent containing probe.txt |
| text_id | File ID of that probe.txt |

3. Set `$dir` to a new absolute private directory on persistent Sprite storage outside the repository and `$python` to the confirmed absolute executable path. Use simple paths without spaces. Stop on any nonzero exit, skipped file or unexpected result. Never reuse a pre-existing destination. The Sprite needs only Python's standard library for transfer and check.

```powershell
& $fly sprites exec -o $org -s $sprite --no-port-forward -- mkdir -m 700 $dir
if ($LASTEXITCODE) { throw 'Private directory creation failed.' }
& $fly sprites file push -o $org -s $sprite tools/t01.py .private/probe/config.json .private/probe/probe.txt .private/probe/probe.pdf "$dir/"
if ($LASTEXITCODE) { throw 'Check the staged files.' }
& $fly sprites exec -o $org -s $sprite --no-port-forward -- $python "$dir/t01.py" read $dir
if ($LASTEXITCODE) { throw 'Read check failed. Do not transfer.' }
```

4. Stop unless the read command exits zero and prints `TXT_BYTES_MATCH`. It checks parent, file name and exact TXT bytes without a Box write or scheduled evidence entry. `METADATA_HTTP_302` indicates the content request was never reached. `CONTENT_HTTP_302` indicates a client-visible download redirect. Stop on any 3xx. Leave the gate open and resolve the supported route with Fly before changing behavior. Do not run the transfer until authorized.

```powershell
& $fly sprites exec -o $org -s $sprite --no-port-forward -- $python "$dir/t01.py" transfer $dir
if ($LASTEXITCODE) { throw 'Transfer unverified. Inspect before taking any further action.' }
```

5. Inspect the new child folder and open its PDF in Box. Confirm agreement with the prepared marker and successful redownload. If a write times out or PDF verification redirects, leave it unverified. Inspect the test folder and private transfer record before any new trial. If the record is complete, use only `check` after the route issue is resolved. The reservation blocks a second transfer in the same directory. No overwrite, delete or automatic retry.

## Two unattended checks

Use a unique unused `$job` name. **Create can replace an existing automation.** Check names first. Use the [native scheduler](https://docs.fly.io/sprites/sprites-2/automations) with a bounded command. The directory and interpreter must contain only trusted simple path characters. Pass no secrets in automation arguments.

```powershell
& $fly sprites automations list -o $org $sprite
& $fly sprites automations create -o $org $sprite $job --cron '*/15 * * * *' --timezone UTC --paused --exec --after sleep_if_woken --timeout 3m -- /bin/sh -c "cd $dir && exec $python $dir/t01.py check $dir"
& $fly sprites automations get -o $org $sprite $job
& $fly sprites automations resume -o $org $sprite $job
```

Close owner UI and disconnect sessions. For each tick inspect `automations get` from the control plane before the next tick overwrites the latest result. Match last_scheduled_at, last_triggered_at, last_finished_at, zero last_exit_code and no skip or error against the expected UTC slot. Confirm sleep independently before the second tick. Retain only redacted references. A manual run, elapsed time or sleep_if_woken alone cannot establish this.

```powershell
& $fly sprites automations get -o $org $sprite $job
& $fly sprites automations pause -o $org $sprite $job
& $fly sprites exec -o $org -s $sprite --no-port-forward -- cat "$dir/checks.jsonl"
```

Expect one transfer and two checks with the same digest prefix and distinct matching times. Each check rediscovers the gateway, reads the persistent transfer record and compares both downloads. Pause the test schedule after evidence collection and verify paused status. Preserve the private record.

## Inference and owner access

After budget approval, discover the selected provider through the same Sprite. Trial [receipt](../fixtures/stage-a/02-toaster.txt), [delivery](../fixtures/stage-a/03-delivery.txt) and [policy](../fixtures/stage-a/01-policy.txt) separately with no tools or answer keys. Require constrained typed facts, line numbers and exact excerpts. Verify normalized values against source text, log model/version, usage, cost ceiling and actual cost. Repeat with changed numbers and an unsupported claim. Fail closed on ungrounded facts. No model has been selected.

Use a dedicated owner organization and [private Sprite URL](https://docs.fly.io/sprites/sprites-2/troubleshooting) with admin-only browser access. Confirm the owner can read a harmless test response and a signed-out client cannot retrieve its body even after redirects. Recheck the actual owner routes at T04. Never make the owner service public.
