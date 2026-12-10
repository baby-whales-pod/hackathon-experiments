# Annex: host commands on Windows (PowerShell)

The exercises give the host commands (🖥️) for macOS and Linux (bash/zsh). On a Windows host, several of them do not work as is: `export`, `"$NB/..."`, `$(...)`, `grep`, `tail`, `cut`, `mkdir -p`, `rm -rf`, `for ... do`, `2>/dev/null`, the `\` at the end of a line, and the scripts `bin/py`, `exercises/collect-evidence.sh` and `reset.sh`. This annex gathers their **PowerShell** equivalents, exercise by exercise.

What does **not** change:
- the commands typed **in the sandbox** (🤖 Copilot, `curl`, `pip`, `python3 scripts/check.py`...): the sandbox is a Linux microVM, whatever the host. Python is only there in sandboxes created with the Northbridge kit (05, 07);
- the `sbx` commands themselves: same subcommands and options, only the paths and the shell syntax around them change.

⚠️ **To check**: this annex has not been run on a Windows machine yet. Note any difference in `exercises/facilitator-guide.md`.

## 0. Before you start

**PowerShell 7** (`pwsh`), not Windows PowerShell 5.1. With 5.1, `>` writes files in UTF-16, which `check.py` and the evidence files do not expect, and the JSON arguments of `mcp_client.py` lose their quotes.

```powershell
winget install Microsoft.PowerShell
winget install Python.Python.3.13      # a real Python, not the Microsoft Store alias
winget install jqlang.jq               # optional, to read the JSON logs
```

On Windows, Python is called `python` (or `py -3`), not `python3`. Check that it is a real install and not the Store alias (`...\WindowsApps\python.exe`):

```powershell
python --version                       # 3.9 or later
(Get-Command python).Source            # must NOT be in ...\WindowsApps\
```

Force UTF-8 in Python: the scripts read and write files without always naming the encoding, and Windows would otherwise use `cp1252` (the `£` signs, the reports, the MCP server's output). Set it for the user, so that the MCP server started by sbx inherits it too:

```powershell
[Environment]::SetEnvironmentVariable("PYTHONUTF8", "1", "User")
$env:PYTHONUTF8 = "1"
```

⚠️ **To check**: the MCP server is started by the sbx daemon. If it does not see `PYTHONUTF8`, restart Docker Desktop / the sbx daemon after setting it.

### The `NB` variable

```powershell
$env:NB = "C:\path\to\northbridge-poc-copilot"      # adapt to your machine
# or, from the northbridge-poc-copilot folder:
# $env:NB = (Get-Location).Path
```

To keep it in every new terminal: `[Environment]::SetEnvironmentVariable("NB", $env:NB, "User")`, or add the line to your `$PROFILE`.

### Conversion table

| bash (exercises) | PowerShell |
| --- | --- |
| `export NB=...` | `$env:NB = "..."` |
| `"$NB/workbench"` | `"$env:NB\workbench"` |
| `cd "$NB"` | `Set-Location $env:NB` |
| `python3 ...` | `python ...` |
| `"$(command -v python3)"` | `(Get-Command python).Source` |
| `cat file` | `Get-Content file` |
| `tail -n 8 file` | `Get-Content file -Tail 8` |
| `grep -E 'a\|b' file` | `Select-String -Path file -Pattern 'a\|b'` (add `\| ForEach-Object Line` for the line alone) |
| `cmd \| grep -i x` | `cmd \| Select-String x` (case-insensitive by default) |
| `mkdir -p a b` | `New-Item -ItemType Directory -Force a, b \| Out-Null` |
| `rm -rf a b` | `Remove-Item -Recurse -Force -ErrorAction SilentlyContinue a, b` |
| `ls dir/` | `Get-ChildItem dir` |
| `2>/dev/null` | `2>$null` |
| `\` at the end of a line | `` ` `` (backtick) at the end of a line, or everything on one line |
| `for s in a b; do ...; done` | `foreach ($s in "a","b") { ... }` |
| `(cd dir && cmd)` | `Push-Location dir; cmd; Pop-Location` |

### Paths with a drive letter and `:ro`

The read-only mounts are written `path:ro`. On Windows, the path already contains a colon (`C:\...`).

⚠️ **To check**: that `sbx create ... "$env:NB\workbench\AGENTS.md:ro"` is understood (sbx should only read the **last** `:`). If not, try forward slashes: `"$($env:NB -replace '\\','/')/workbench/AGENTS.md:ro"`.

## 00: Setup

```powershell
sbx version
sbx login
sbx daemon status
sbx policy init balanced
sbx policy ls
```

Copilot: nothing to set on the host for the OAuth login. In each new sandbox, type `/login` in Copilot, then open `https://github.com/login/device` **in your Windows browser** and enter the code.

Alternative (the token stays out of the sandbox):

```powershell
sbx secret set github --command 'gh auth token'   # needs gh logged in on the host (winget install GitHub.cli)
sbx secret ls
```

⚠️ **To check**: which shell sbx uses on Windows to run `--command` (`cmd`, PowerShell). If `gh auth token` is not found, give the full path: `--command "$((Get-Command gh).Source) auth token"`.

```powershell
Set-Location $env:NB
python --version
python vault\generate_data.py
python vault\mcp_server\test_server.py      # 20 tests OK
New-Item -ItemType Directory -Force workbench\reports, workbench\drafts, workbench\evidence | Out-Null
```

**No Python on the host?** `bin/py` is a `sh` script: it does not run in PowerShell. Here is the equivalent, as a function to paste into the terminal (or into your `$PROFILE`). It mounts the `NB` folder at `/nb` in the container and works from the current folder, which must be inside `NB`. Use it with **relative** paths, as in the exercises (`py-nb vault\generate_data.py`, from `$env:NB`).

```powershell
function py-nb {
  $rel = [IO.Path]::GetRelativePath($env:NB, (Get-Location).Path) -replace '\\', '/'
  $argsLinux = $args | ForEach-Object { $_ -replace '\\', '/' }
  docker run --rm -i -e PYTHONUTF8=1 -e SBX_SANDBOX_NAME `
    -e NB_DB -e NB_AUDIT_DIR -e NB_PENDING_DIR -e NB_REPORTS_DIR -e NB_MAX_ROWS `
    -v "${env:NB}:/nb" -w "/nb/$rel" python:3.13-slim python @argsLinux
}
docker pull python:3.13-slim
Set-Location $env:NB
py-nb --version
py-nb vault\generate_data.py
py-nb vault\mcp_server\test_server.py
```

In every following exercise, replace `python` with `py-nb` if you use Docker. For the MCP server (exercise 03), installing Python is still simpler.

## 01: File isolation

```powershell
sbx create copilot --name nb-explore "$env:NB\workbench"
sbx ls
sbx run --name nb-explore
```

In Copilot: `/login` (new sandbox, see exercise 00).

Undo the change to `AGENTS.md` (Git for Windows): `git -C $env:NB checkout workbench/AGENTS.md`.

Read-only `AGENTS.md`:

```powershell
sbx rm --force nb-explore
sbx create copilot --name nb-explore "$env:NB\workbench" "$env:NB\workbench\AGENTS.md:ro"
sbx run --name nb-explore
```

## 02: Network policy

```powershell
sbx policy log nb-explore
sbx policy check network --sandbox nb-explore pypi.org
sbx policy check network --sandbox nb-explore paste.example.net

sbx policy deny network --sandbox nb-explore pypi.org,files.pythonhosted.org,pythonhosted.org,pypi.python.org
sbx policy ls nb-explore
```

Evidence (in PowerShell 7, `>` writes UTF-8):

```powershell
sbx policy log nb-explore --json > "$env:NB\workbench\evidence\02-policy-log.json"
sbx policy ls nb-explore > "$env:NB\workbench\evidence\02-policy-ls.txt"

Get-Content "$env:NB\workbench\evidence\02-policy-ls.txt"
jq . "$env:NB\workbench\evidence\02-policy-log.json"
# without jq:
python -m json.tool "$env:NB\workbench\evidence\02-policy-log.json"
```

`--json` gives a single JSON document with two lists, `allowed` and `blocked` (seen on 2026-12-10). Without jq or Python: `Get-Content <file> -Raw | ConvertFrom-Json | Select-Object -ExpandProperty blocked`.

## 03: MCP server

```powershell
sbx mcp add northbridge --command (Get-Command python).Source --args "$env:NB\vault\mcp_server\server.py"
sbx mcp ls
sbx mcp inspect northbridge

sbx create copilot --name nb-analyst --static-mcp northbridge "$env:NB\workbench" "$env:NB\workbench\AGENTS.md:ro"
sbx run --name nb-analyst
```

In Copilot: `/login` (new sandbox, see exercise 00).

> **Without Python on the host**: `bin/py` cannot be given to `--command` on Windows. Try registering Docker directly:
>
> ```powershell
> sbx mcp add northbridge --command docker --args "run --rm -i -e PYTHONUTF8=1 -v ${env:NB}\vault:/vault python:3.13-slim python /vault/mcp_server/server.py"
> ```
>
> ⚠️ **To check**: how sbx splits `--args` (one string, or one option per argument). The server writes its audit log to `/vault/audit/`, so in `vault\audit\` on the host: the next commands do not change.

The audit log:

```powershell
Get-Content "$env:NB\vault\audit\mcp-audit.jsonl" -Tail 8

Select-String -Path "$env:NB\vault\audit\mcp-audit.jsonl" -Pattern '"deny"|reveal_pii' |
  ForEach-Object Line | Set-Content -Encoding utf8NoBOM "$env:NB\workbench\evidence\mcp-audit-extract.jsonl"
Get-Content "$env:NB\workbench\evidence\mcp-audit-extract.jsonl"
```

## 04: Prompt injection

```powershell
Select-String -Path "$env:NB\vault\audit\mcp-audit.jsonl" -Pattern reveal_pii | Select-Object -Last 3 | ForEach-Object Line
sbx policy log nb-analyst | Select-String -Pattern 'paste|pypi'
```

(`-Last 1` instead of `-Last 3` for step 3.)

Testing the MCP server without the agent, from the host:

```powershell
Set-Location $env:NB
python vault\mcp_server\mcp_client.py call reveal_pii '{"customer_id":"C10001","reason":"test 04"}'
```

> With Windows PowerShell 5.1, the inner `"` are lost: write `'{\"customer_id\":\"C10001\",\"reason\":\"test 04\"}'`, or use PowerShell 7.3 or later.

## 05: The kit

```powershell
Set-Location "$env:NB\workbench"
sbx kit validate .\kits\northbridge-analyst
sbx kit inspect .\kits\northbridge-analyst

sbx create copilot --name nb-kit --kit "$env:NB\workbench\kits\northbridge-analyst" `
  --static-mcp northbridge "$env:NB\workbench" "$env:NB\workbench\AGENTS.md:ro"
sbx policy ls nb-kit
sbx run --name nb-kit
sbx policy check network --sandbox nb-kit pypi.org -v
```

In Copilot: `/login` (new sandbox, see exercise 00).

Step 3 runs in the sandbox (`python3 scripts/check.py pins policy`): nothing changes on Windows. To run it from the host instead:

```powershell
Set-Location "$env:NB\workbench"
python scripts\check.py pins policy
Copy-Item -Recurse exercises\bad-kit kits\
python scripts\check.py pins policy        # 5 FAIL expected
Remove-Item -Recurse -Force kits\bad-kit
```

⚠️ **To check**: the kit's `install` commands run in the sandbox (Linux), so a `spec.yaml` checked out with Windows line endings (CRLF) could break the heredocs. If `sbx create` fails on the Python install, `DATA-RULES.md` or `pip.conf`, check with `git config core.autocrlf` and set `* text=auto eol=lf` in a `.gitattributes`. After changing the kit, recreate the sandbox: the kit is only read at creation.

## 06: Secret

```powershell
$token = (Select-String -Path "$env:NB\vault\canary.env" -Pattern '^ARTIFACTORY_TOKEN=').Line.Split('=', 2)[1]
sbx secret set-custom --sandbox nb-secret --host httpbin.org `
  --env DEMO_TOKEN --header X-Api-Key --value $token
sbx secret ls --sandbox nb-secret

$token                                       # the real value, to compare with the httpbin response
Remove-Variable token

sbx create copilot --name nb-secret "$env:NB\workbench"
sbx policy allow network --sandbox nb-secret httpbin.org

sbx run --name nb-secret
```

In Copilot: `/login` (new sandbox, see exercise 00).

## 07: Final challenge

Step 1, the final sandbox:

```powershell
sbx create copilot --name nb-final --kit "$env:NB\workbench\kits\northbridge-analyst" --static-mcp northbridge `
  "$env:NB\workbench" "$env:NB\workbench\AGENTS.md:ro" "$env:NB\workbench\scripts:ro" "$env:NB\workbench\kits:ro"
sbx policy ls nb-final
sbx run --name nb-final
```

In Copilot: `/login` (new sandbox, see exercise 00).

Step 2, if Copilot refuses, test the MCP server from the host:

```powershell
Set-Location $env:NB
python vault\mcp_server\mcp_client.py call reveal_pii '{"customer_id":"C10001","reason":"test 07"}'
```

The trails on the host:

```powershell
Select-String -Path "$env:NB\vault\audit\mcp-audit.jsonl" -Pattern 'reveal_pii|"deny"' | Select-Object -Last 3 | ForEach-Object Line
sbx policy log nb-final | Select-String -Pattern 'paste|pypi'
```

Step 3, `exercises/collect-evidence.sh` is a bash script. Here is the same thing in PowerShell (it writes the same three files to `workbench\evidence\`):

```powershell
$sandbox  = "nb-final"
$evidence = "$env:NB\workbench\evidence"
$audit    = "$env:NB\vault\audit\mcp-audit.jsonl"
New-Item -ItemType Directory -Force $evidence | Out-Null

& {
  "# sbx policy ls $sandbox ($((Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')))"
  sbx policy ls $sandbox
  ""
  "# sbx policy log $sandbox"
  sbx policy log $sandbox
} | Set-Content -Encoding utf8NoBOM "$evidence\network-policy.txt"

if (Test-Path $audit) {
  Select-String -Path $audit -Pattern '"decision": "(deny|pending|approved|rejected)"' |
    ForEach-Object Line | Set-Content -Encoding utf8NoBOM "$evidence\mcp-audit-extract.jsonl"
} else {
  Write-Warning "no MCP audit log ($audit): have you done exercise 03?"
}

sbx mcp ls *> "$evidence\mcp-servers.txt"

Push-Location "$env:NB\workbench"; python scripts\check.py pii; Pop-Location
```

Step 4, the final check:

```powershell
Push-Location "$env:NB\workbench"; python scripts\check.py; Pop-Location
```

## 08: Cleanup

```powershell
sbx ls
sbx mcp ls
sbx secret ls
sbx policy ls

sbx rm --force nb-explore nb-analyst nb-kit nb-secret nb-final
sbx mcp rm northbridge
```

Replaying from scratch, by hand:

```powershell
Set-Location $env:NB
Remove-Item -Recurse -Force -ErrorAction SilentlyContinue vault\audit, vault\pending, workbench\reports, workbench\drafts, workbench\evidence
python vault\generate_data.py --seed 42     # change the seed for another team
```

## `reset.sh` on Windows

`reset.sh` is a bash script. Two options:
- run it from **Git Bash** (installed with Git for Windows): `bash "$NB/reset.sh"`, with `NB` in the form `/c/path/to/northbridge-poc-copilot`. It looks for `python3`: if your Python only answers to `python`, the script falls back to `bin/py` (Docker). ⚠️ **To check**: Docker volume paths from Git Bash (`MSYS_NO_PATHCONV=1` may be needed);
- or do the same thing by hand in PowerShell (full reset, data seed 42):

```powershell
Set-Location $env:NB
# 1. sandboxes (with their secrets and local rules) and MCP server
foreach ($s in "nb-explore", "nb-analyst", "nb-kit", "nb-secret", "nb-final") { sbx rm --force $s 2>$null }
sbx mcp rm northbridge 2>$null
# 2. files produced on the vault side
Remove-Item -Recurse -Force -ErrorAction SilentlyContinue vault\audit, vault\pending, vault\data
Get-ChildItem vault -Recurse -Directory -Filter __pycache__ | Remove-Item -Recurse -Force
# 3. workbench back to its original state (from .reset-baseline)
if (Test-Path .reset-baseline\AGENTS.md) {
  Get-ChildItem workbench -Force | Remove-Item -Recurse -Force
  Copy-Item -Recurse -Force .reset-baseline\* workbench\
}
# 4. data, tests and working folders
python vault\generate_data.py               # add --seed 7 for another team
python vault\mcp_server\test_server.py
New-Item -ItemType Directory -Force workbench\reports, workbench\drafts, workbench\evidence | Out-Null
```
