# Windows setup for the Bureau

**Gate A is open.** Inference budget is $0. There is no approved spend or authorization to enable billable services. The installed CLI is local to this checkout. The owner completed registration and Fly CLI login. Read-only inventory found zero Sprites on Dec 28. Skip the login block when already authenticated. In a new PowerShell session set the path variables from the first two lines, then set the organization and Sprite variables below without repeating login.

## Owner · register and sign in

1. Register directly at [Fly.io](https://fly.io/app/sign-up) and verify the email. Create a separate synthetic Box account with no real documents. Do not add a payment method, enable paid features, or create an inference account for this step.
2. In a private Windows PowerShell window, run the block below. Approve [Fly's browser login](https://docs.fly.io/flyctl/auth-login/) yourself. Keep browser prompts, login URLs, CLI output and login codes private. The CLI saves login state in the user's Fly configuration. The project does not need a copy.
3. Use the organization **slug** from the list. Check the identity on your screen. Stop on errors or an unexpected account.

```powershell
$repo = Join-Path $HOME 'Desktop\Git\North-Pole-Returns'
$fly = (Resolve-Path -LiteralPath "$repo\.local\flyctl\flyctl.exe" -ErrorAction Stop).Path
Set-Location -LiteralPath $HOME
if ($env:FLY_ACCESS_TOKEN -or $env:FLY_API_TOKEN -or $env:SPRITE_TOKEN) {
    throw 'An environment token could override browser login. Use a clean shell.'
}
& $fly version
if ($LASTEXITCODE) { throw 'Check the CLI installation.' }
& $fly auth login
if ($LASTEXITCODE) { throw 'Login did not complete.' }
& $fly auth whoami
if ($LASTEXITCODE) { throw 'Could not verify login.' }
& $fly orgs list
if ($LASTEXITCODE) { throw 'Could not list organizations.' }
$org = Read-Host 'Fly organization slug'
$sprite = 'north-pole-bernard'
& $fly sprites list -o $org
if ($LASTEXITCODE) { throw 'Check the organization and Sprites access.' }
```

Use the [dashboard](https://fly.io/dashboard) to confirm the intended organization, admin membership, [Sprites 2 availability](https://docs.fly.io/sprites/quickstart), free balance, storage charges and [plan terms](https://fly.io/pricing/). Organizations new to Sprites start on version 2. Avoid changing an existing shared organization's settings. Do not assume event participation covers usage.

In the synthetic Box account, make sibling folders **Inbox**, **Dossiers** and **T01 Probe**. Leave the first two empty. In **T01 Probe**, upload only the unchanged `probe.txt` from the local folder identified below. The original .private/t01 pair is obsolete.

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath "$repo\.private\probe\probe.pdf"
Get-Content -LiteralPath "$repo\.private\probe\probe.txt" -Tail 1
Join-Path $repo '.private\probe\probe.txt'
```

Compare the two digests locally, ignoring letter case. If they match, use the last printed path in the Box file picker. If either file is missing or the digests differ, use the [local preparation command](../README.md) to create a fresh pair. Leave the PDF off Box.

**Stop here for account-only preparation.** Keep this PowerShell window open to retain the four path and target variables. No token export, API key, public URL or automation is needed.

## Owner · conditional target preparation

Only proceed when you have confirmed a no-charge target and want to create it, or have separately authorized the associated cost. Stop on any billing prompt or uncertainty. Even a stopped Sprite can have storage costs. You can also leave this section for me once authorized.

The following block creates one persistent, initially stopped Sprite. Check the name first. Skip creation if you already have a suitable target. The flag `--no-start` requires Sprites 2. Leave ephemeral disk disabled and retain private URL defaults.

```powershell
$existing = @(& $fly sprites list -o $org --quiet)
if ($LASTEXITCODE) { throw 'Could not check existing names.' }
if ($existing -contains $sprite) { throw 'Name in use. Inspect the target before proceeding.' }
if ((Read-Host 'Type CREATE only after confirming the budget and organization') -ne 'CREATE') {
    throw 'No Sprite created.'
}
& $fly sprites create -o $org $sprite --no-start --skip-console --label bureau:bernard
if ($LASTEXITCODE) { throw 'Creation unconfirmed. Check the dashboard before retrying.' }
& $fly sprites info -o $org $sprite
if ($LASTEXITCODE) { throw 'Check the target in the dashboard.' }
```

Verify runtime version 2, private access, intended organization and label. Do not enable public access, start a service or open a console.

## Owner · authorize only the synthetic Box account

In the selected Fly organization open **Sprites → Connectors → Add connector → Box**. Confirm the account before approving OAuth. [Fly documents account-wide Box access](https://fly.io/sprites/ecosystem/). Disable **Allow all sprites**, restrict by both the target name prefix and its unique label, and save the policy after OAuth. A prefix can match several names. Confirm only this target matches. Stop if the grant cannot be isolated.

Keep folder IDs, account details, tokens and URLs private. Tell me when the local CLI is signed in and whether the synthetic grant is ready. The organization slug and Sprite name are sufficient to identify an approved target. Do not paste command output.

## Engineering work I can perform

I can continue offline development immediately. Once target usage is authorized, I can verify private access, inspect discovery and the dashboard-confirmed routes, prepare private configuration and run the [read-only download check](platform.md). After that succeeds and the isolated write and schedule are authorized, I can verify upload bytes and two native scheduled checks. Inference remains disabled at $0. No automatic login, billing changes, publishing or Git operations are required for these checks.
