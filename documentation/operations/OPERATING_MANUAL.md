# Windows operating manual

Use `.\aegis.ps1 data analyze MSFT` for one company and `.\aegis.ps1 data issues MSFT` for the underlying checks. Omit the symbol on analyze for the three-company pilot. [Historical performance](../financial-models/FINANCIAL_METHODOLOGY.md) explains the cutoff and private HTML procedure.

Before modeling, run `.\aegis.ps1 data status` and `.\aegis.ps1 data quality PFE`. Check the [warehouse guide](../data/FINANCIAL_WAREHOUSE.md) for company history, cutoff and private copy instructions.

[Quick reference](QUICK_REFERENCE.md) · [Troubleshooting](TROUBLESHOOTING.md) · [Guide index](../README.md)

## 1. Open the right checkout

Open the repository in File Explorer. Type `powershell` in the address bar and press Enter. Alternatively open PowerShell from Start, type `Set-Location -LiteralPath ` and drag the project folder into the window before pressing Enter. Run each command here from that root unless instructed otherwise.

```powershell
git rev-parse --show-toplevel
git branch --show-current
git status --short --branch
code .
```

Check the directory and branch before editing. This review uses `codex/repository-consolidation`. Blank file status means no tracked edits or visible new files. If `code` is missing use VS Code → File → Open Folder. Select PowerShell in its terminal.

**Updating is optional and connected.** On a clean tracking branch with a verified upstream, after backup and authorization to contact GitHub, run `git fetch origin` then `git log --oneline HEAD..'@{upstream}'`. This updates local remote references and lists incoming commits. Inspect changes, especially to dependencies and state. Stop services, then `git pull --ff-only` only when the intended branch can advance directly. These commands may require Git credentials. Stop on divergence, local changes or missing upstream. Keep review branches local. Never reset local work. Repeat [installation](../getting-started/INSTALLATION.md) if the lock changed.

## 2. Check the runtime and home

Except for connected updates and explicitly authorized data acquisition, the following commands are local, require no external key and incur no provider charges. The private server requires a local password. Complete [installation](../getting-started/INSTALLATION.md) or [offline setup](../getting-started/OFFLINE_SETUP.md) first. If restoring, use [recovery](BACKUP_AND_RECOVERY.md) before initializing.

```powershell
.\aegis.ps1 help
$privateRoot = if ($env:AEGIS_HOME) { $env:AEGIS_HOME } else { Join-Path $HOME '.aegis-offline' }
Get-Item -LiteralPath $privateRoot -ErrorAction SilentlyContinue
.\aegis.ps1 inventory
```

Help lists actions. Confirm the intended home, especially if the directory is missing. Inventory reads public dates, quality flags and available private coverage without creating a warehouse. For a custom home, set `$env:AEGIS_HOME` before defining `$privateRoot`. Use the same absolute path in every session. In a development checkout run `.\.venv\Scripts\python.exe -V` and `uv pip check`. Expect 3.12 and satisfied dependencies. If both environments exist PowerShell selects `.venv` first.

## 3. Start, inspect and stop

```powershell
.\aegis.ps1 doctor
.\aegis.ps1 start
```

Doctor creates private folders and the operations ledger if absent. Look for `offline` true and `sqlite` ok. Missing model files are acceptable for cached analytics. Start runs one foreground server per home with no worker or scheduler. Enter at least 32 random printable ASCII characters from a password manager when prompted. Keep the terminal open and use `operator` as the username. The loopback service uses HTTP. Never expose or forward its port.

| Local link | What to inspect |
| --- | --- |
| [Library](http://127.0.0.1:3000/library) | Available companies, flagged fields and saved valuations |
| [Market dashboard](http://127.0.0.1:3000/market/) | Select PFE, compare quarterly and annual statements, Treasury history and bond groups |
| [Operations Center](http://127.0.0.1:3000/) | Queue, pauses, failures, evidence, decisions and receipts |
| [Draft](http://127.0.0.1:3000/draft) | Read the current cached notebook without saving |

From a second terminal with matching settings run `.\aegis.ps1 health` for a live HTTP and SQLite response of `ok`. Run `.\aegis.ps1 status` for ledger diagnostics even when the server is down. Status may initialize ledger tables. Check `recent_failures`, `expired_leases`, `unsettled`, `paused` and `data_alerts` before retrying work. The history and trace commands in [agent operations](../agents/AGENT_OPERATIONS.md) expose private audit records. Server diagnostics go to the foreground terminal. There is no general rotating application log.

Stop with Ctrl+C in the server terminal or `.\aegis.ps1 stop` in the second terminal. The latter writes a stop request. Wait for the first prompt to return. Health should then fail to connect. To restart, run `.\aegis.ps1 start` again. If the lock or port is busy, locate the original terminal and check its home. Never delete live locks. A custom `AEGIS_PORT` changes all private URLs.

For the standalone saved site, `.\aegis.ps1 dashboard` starts [port 8000](http://127.0.0.1:8000/) without authentication, private data or ledger changes. Stop it with Ctrl+C in that window. The private stop action does not manage the preview. Avoid following external links when offline.

## 4. Analyze and save

```powershell
$coverage = .\aegis.ps1 inventory | ConvertFrom-Json
$coverage.issuers | Select-Object -First 5
$cached = Get-Content -Raw -Encoding UTF8 .\docs\snapshot.json | ConvertFrom-Json
($cached.issuers | Where-Object symbol -EQ PFE).ttm
.\aegis.ps1 value PFE
.\aegis.ps1 research
Get-ChildItem "$privateRoot\data\valuations","$privateRoot\data\reports"
```

The first commands read cached coverage and trailing figures. Value saves or verifies a content-addressed JSON calculation record. It can withhold fair value when market or financing assumptions are absent. Research saves a dated private HTML notebook covering the snapshot. Open the printed path locally in a browser. Check cutoff, accession, warnings and missing evidence. A forecast error can leave a partial draft. See [methodology](../financial-models/FINANCIAL_METHODOLOGY.md) before adding authorized price files.

For a complete synthetic valuation use `.\aegis.ps1 value --example`. For **synthetic Excel and Word reports**, use a separate, disposable home in a fresh PowerShell session so fixture tables cannot replace the working warehouse view. Do not set `AEGIS_STATE` in this session.

```powershell
$env:AEGIS_HOME = Join-Path $HOME ("aegis-demo-" + [guid]::NewGuid())
.\aegis.ps1 doctor
.\aegis.ps1 reports
Get-ChildItem "$env:AEGIS_HOME\outputs\draft\2025\Q1" -Recurse -File
```

Expect a keyed folder containing market and quarterly workbooks, a quarterly Word outlook, issuer documents and a manifest. These writes include synthetic DuckDB, Parquet and task history. Repeated identical runs can reuse validated artifacts. Close the demo shell to return to normal settings. There is no equivalent verified live Excel or Word export for an arbitrary cached issuer.

## 5. Routine maintenance

- [Agents](../agents/AGENT_OPERATIONS.md) covers the mock cycle, local inference prerequisites, history, failed jobs and approval.
- [Refresh](../data/DATA_MANAGEMENT.md) covers connected capture, offline replay and data checks. Website changes require [separate review](../website/WEBSITE_MAINTENANCE.md).
- Run `.\aegis.ps1 test` from a stopped, clean development checkout. Expect pytest totals, temporary fixture writes and no live provider traffic. See [verification](../development/TESTING.md) for the complete gate.
- Stop all writers before the [backup and restore procedure](BACKUP_AND_RECOVERY.md). Keep receipts separately. For failures use the [symptom guide](TROUBLESHOOTING.md).

Use `.\aegis.ps1 data ratios MSFT` for [extended historical ratios](../financial-models/FINANCIAL_METHODOLOGY.md#extended-historical-ratios) and review all eligibility holds.
