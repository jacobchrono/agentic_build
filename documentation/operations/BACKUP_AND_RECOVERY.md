# Backup checklist and Windows recovery

The runtime backup excludes browser storage, lab temporary catalogs and downloaded scenario files. Record seed, cutoff and assumptions and preserve any wanted exports separately. Back up private automation scopes and unintegrated patches on protected storage. See [interrupted work](../development/DEVELOPMENT_ENVIRONMENT.md).

A Git checkout restores source and approved snapshots. Private evidence, licensed inputs, run history, assumptions, model binaries, credentials, local notes and unpublished changes require separate protection.

## Before changes and after important research

1. From the project root verify the intended home with [the manual](OPERATING_MANUAL.md). Record `git rev-parse HEAD`, `git status --short`, runtime, latest report names, inventory dates and representative run IDs privately. Preserve the reviewed commit on encrypted media if it exists only locally.
2. Stop the server, all writers and model sessions. Check there are no open transactions. If a WAL remains, let the owning application finish checkpointing. Never remove journals manually. Confirm retention and backup rights.
3. Use a fresh destination on a private encrypted volume. The example assumes drive E exists and is authorized. Run locally without keys or provider calls.

```powershell
$copy = Join-Path 'E:\Aegis' (Get-Date -Format 'yyyyMMdd-HHmmss')
.\aegis.ps1 backup $copy --authorized
if ($LASTEXITCODE) { throw 'Backup failed' }
Get-FileHash "$copy\inventory.json" -Algorithm SHA256
```

4. Compare with `inventory_sha256` in the receipt and keep that trusted digest separately. Record the run and additional file counts. Inspect `inventory.json` privately. Verify expected folders against the [data map](../data/DATA_MANAGEMENT.md). This is an allowlisted copy, not full disk imaging. An absent operations ledger may be initialized during backup. Store a second encrypted copy off the machine. Rehearse before retiring any earlier copy.

The backup includes SQLite operations and optional reader in `ledger`, catalog and tasks databases, supported input/output and data subtrees in `content`. Files are checked by hash and databases inspected. Use regular files. The backup refuses linked inputs, including Windows junctions and hard-linked files. Keep SQLite files and journals independent as well. Model names, sizes and hashes are recorded separately from binaries. Preserve GGUF files, model server, password manager, private environment, ignored reviews, logs, custom files outside the [allowlist](../../src/aegis/ops/recovery.py) and any container volumes separately. Hashes establish integrity only against a trusted receipt.

## Replace a computer or rehearse

1. Use a standard account with exclusive access to the destination. Install Git and the [locked environment](../getting-started/INSTALLATION.md) or a verified [offline kit](../getting-started/OFFLINE_SETUP.md). Restore the intended commit from a trusted repository or source backup. Verify it against the recorded revision. Do not initialize the recovery destination.
2. Mount the encrypted backup, set `$copy` to its existing folder and compare `Get-FileHash "$copy\inventory.json" -Algorithm SHA256` to your trusted digest. Stop if anything differs or if contents are linked or untrusted.
3. Run from the new project root. Use a new absolute home outside the repository, with sufficient free space. The example generates a unique destination.

```powershell
$new = Join-Path $HOME ("aegis-restored-" + [guid]::NewGuid())
.\aegis.ps1 restore $copy $new
if ($LASTEXITCODE) { throw 'Restore failed. Preserve source and investigate.' }
$env:AEGIS_HOME = $new
.\aegis.ps1 doctor
.\aegis.ps1 inventory
.\aegis.ps1 status
.\aegis.ps1 ops history
Get-ChildItem "$new\data\reports","$new\outputs" -Recurse -File -ErrorAction SilentlyContinue
```

4. Expect validated SQLite and DuckDB where present, restored report files and all switches paused. Check counts, last filings, quarantine and run details against your records. Compare representative file hashes, including original valuation JSON. Inspect `expected-models.json` and verify separately obtained binaries with `Get-FileHash`. Restore approved credentials from the password manager only as needed.
5. Follow [startup](OPERATING_MANUAL.md), using the new home in both terminals. Check health, library, evidence and a saved report. Review holds, expired leases and stale quotes before any controlled resume. Scheduling stays off. Retain the source. Explicitly select the verified home on future starts.

A Windows rehearsal restored a populated synthetic DuckDB catalog, task and operations databases, Parquet, valuation JSON, HTML, Excel and Word drafts to an empty destination. The mock committee history and trace matched, all four switches were paused and a second restore to the populated directory was refused. The rehearsal used temporary fixture data. Licensed files, real model binaries and a separate replacement computer remain acceptance checks. On error leave the archive intact, use a fresh destination and compare the trusted inventory again.
