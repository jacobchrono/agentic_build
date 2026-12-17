# Aegis Capital Intelligence 1.0 · Offline Stable Edition

**Private use only.** Choose the Linux kit for a workstation or Windows 11 with WSL2. It includes 70 local dependency wheels, the release source, dashboard, financial snapshots and tests. Supply a working **64-bit CPython 3.12 with venv and ensurepip**. A browser and at least 2 GiB of free disk space are recommended. No Codex, uv, Docker, hosted account or model is needed. Keep private state on an encrypted disk.

## First start on Windows 11 with WSL2 or native Linux

Use an existing x86-64 Linux installation. Ubuntu 24.04 under WSL2 is the recommended Windows target. The tested machine is Debian 13 x86-64, CPython 3.12.14, glibc 2.41. WSL2 itself was not tested. Some wheels require glibc 2.34 or newer. On Windows, open your Linux terminal and copy the release ZIP and checksum file into a private Linux folder. Use the Linux filesystem for the application and databases.

From the folder holding the release files, run

```sh
umask 077
grep '  Aegis-1.0-linux-x86_64.zip$' SHA256SUMS | sha256sum -c -
python3.12 -m zipfile -e Aegis-1.0-linux-x86_64.zip .
cd Aegis-1.0
sh ./aegis install
sh ./aegis doctor
sh ./aegis start
```

Compare the kit hash against a trusted copy before extraction. Always extract into a fresh directory. Install once. If installation fails, keep the error and use a fresh extraction after correcting the prerequisite. The installer refuses to replace an existing environment. It checks pinned hashes, installs only local binary wheels and runs `pip check`. If Python is missing, provision CPython 3.12, its venv package and any system dependencies from trusted installation media first.

1. At the hidden prompt enter a unique password of at least 32 printable ASCII characters from a password manager. This sets the password for that server process. Do not enter credentials in commands or files.
2. Visit **http://127.0.0.1:3000/library**. Sign in as `operator` using that password. Use a local browser profile with extensions and external prefetch disabled. Keep the terminal open.
3. Choose **Dashboard** to explore financial statements, corporate bond samples and Treasury yields. Choose a ticker in the library to inspect actual Python calculations. Expand a row for the formula, evidence and limitations. **Research draft** builds a private historical review.
4. **Operations Center** opens the existing authenticated views. Select **Archive** for completed research. A new home is empty. **System status** shows the queue, failures, data and budget alerts, scheduler and pause controls.
5. Stop with Ctrl+C or run `sh ./aegis stop` from another terminal using the same home. Wait for the shutdown message. Close the browser profile to clear cached Basic credentials.

On later starts run only `sh ./aegis start`. For a different local port set `AEGIS_PORT` in both terminals. An approved secrets manager can inject `AEGIS_OPS_TOKEN` into the web process. The launcher never displays it. All commands below run from the extracted root.

### Windows shortcuts and native Windows

`Aegis.cmd` uses the default WSL distribution when it detects Linux wheels. Use `Aegis.cmd install` once, then `Aegis.cmd start` or double-click to start. Windows drives and WSL path conventions differ. Prefer the Linux instructions above and keep the home in Linux. For a native Windows installation use the source ZIP and a matching Windows wheelhouse prepared on Windows. Use short private NTFS paths, restricted ACLs and BitLocker. With CPython 3.12 and its launcher installed, use PowerShell.

```powershell
py -3.12 -I offline.py install
py -3.12 -I offline.py doctor
py -3.12 -I offline.py start
```

Replace `sh ./aegis` below with `py -3.12 -I offline.py` for native Windows. The Linux wheels do not install on native Windows, macOS or ARM. Native Windows and the Windows wrapper remain unverified.

## Operating modes and private files

The default home is `~/.aegis-offline`. Set `AEGIS_HOME` to a different absolute private directory outside the release if needed. On Linux the directory must be owner-only, mode 0700. Use one local disk and one owner. Never point this at a live development checkout or Pages. Do not run two copies of a queue. The preset ignores hosted keys and spending authorization and does not run schedulers or workers at startup.

| Task | Command |
| --- | --- |
| Readiness and local model inventory | `sh ./aegis doctor` |
| Check the running console | `sh ./aegis health` |
| Inspect the durable state | `sh ./aegis status` |
| Export current coverage privately | `sh ./aegis inventory > "$HOME/aegis-coverage.json"` |
| Recalculate snapshot financials | `sh ./aegis value AAPL` |
| Produce a filing-based HTML draft | `sh ./aegis research` |
| Run the synthetic DCF and chronological price experiment | `sh ./aegis value --example --evaluate` |
| Create clearly synthetic Excel and Word drafts | `sh ./aegis reports` |
| Run one scripted IBM committee demonstration | `sh ./aegis demo` |
| List research, inspect evidence | `sh ./aegis ops history` and `sh ./aegis ops trace RUN_ID` |
| Run the offline regression suite in temporary stores | `sh ./aegis verify` |

**Deterministic mode** works without any inference. Valuations are content-addressed in `data/valuations`, dated drafts go in `data/reports` and synthetic workbooks and reports go in `outputs/draft`. The warehouse under `data` keeps synthetic batches separate from cached Finnhub observations. The example uses fictional inputs. Report results remain drafts and do not constitute investment recommendations.

**Demonstration mode** uses the existing queue and committee with scripted responses. Select Offline demonstrations in the console. The scripted Risk veto and mock-provider gate prevent approval. It neither demonstrates actual intelligence nor predicts returns.

**Optional local model** requires an independently supplied, authorized model and server supporting constrained JSON and token receipts. Place approved GGUF files in the private home's `models` directory or set `AEGIS_GGUF` to a regular local file. Doctor reports sizes and hashes. Validate the license, provenance and expected digest yourself. An installed file alone does not authorize inference. Keep the server offline and bound only to loopback.

```bash
llama-server -m "$AEGIS_GGUF" -t 2 -c 4096 -np 1 --host 127.0.0.1 --port 8124 --jinja -a local-research
```

In a second terminal, after authorizing local processing, use

```sh
export AEGIS_MODEL=local-research
sh ./aegis status
sh ./aegis ops pause paid
sh ./aegis ops submit IBM --kind weekly
sh ./aegis ops worker --once
sh ./aegis ops history
```

Inspect the queue first. The worker drains ready matching stages, potentially from more than one run. Stop the separate server with Ctrl+C. All assigned models must be available through that same local endpoint. No model download or hosted fallback occurs. For one authorized snapshot schedule check use `sh ./aegis ops schedule IBM --once`. See [budget and review controls](Aegis-GitHub/aegis-capital/DEPLOYMENT.md#resource-controls). Risk, compliance, audit, evidence verification and human review remain mandatory. Never equate successful trace replay with investment quality.

## Authorized local inputs

Store permitted files in the private home's `inputs` folder. Use only files you have rights to process and retain. Always pass actual paths. Do not mix raw, split-adjusted and total-return prices.

```sh
sh ./aegis research --csv "$HOME/.aegis-offline/inputs/prices.csv" --authorized
sh ./aegis value IBM --inputs "$HOME/.aegis-offline/inputs/assumptions.json" --market "$HOME/.aegis-offline/inputs/market.parquet" --authorized --evaluate
```

The first command uses the [raw close format](Aegis-GitHub/aegis-capital/RESEARCH.md). The second accepts the [valuation JSON and CSV or Parquet Market contract](Aegis-GitHub/aegis-capital/VALUATION.md). The price study requires appropriate dated raw prices. Historical beta needs a matching authorized benchmark. Missing inputs withhold results. Re-run the same valuation to validate and reuse an unchanged artifact. For private dated roster imports and reconciliation use the [existing roster commands](Aegis-GitHub/aegis-capital/OPERATIONS.md#dated-index-rosters) with `sh ./aegis ops coverage` and omit all network flags. No index roster is bundled.

## Cold backup, restoration and emergency stop

Stop all writers, model servers and the console first. `pause all` blocks new assignments, worker claims, paid reservations and schedules. It preserves completed records. Use a new destination on encrypted storage outside the home and source tree. Review permitted retention and backup rights before confirming `--authorized`.

```sh
sh ./aegis ops pause all
sh ./aegis stop
sh ./aegis status
sh ./aegis backup "$HOME/Aegis-backup-01" --authorized
sh ./aegis restore "$HOME/Aegis-backup-01" "$HOME/Aegis-recovered-01"
export AEGIS_HOME="$HOME/Aegis-recovered-01"
sh ./aegis doctor
sh ./aegis status
sh ./aegis ops history
sh ./aegis start
```

Verify that the source server exited before backup. The backup command refuses an active launcher lock. Stop standalone commands as well. The ledger uses SQLite backup and integrity checks. The additional inventory covers the cold DuckDB catalog, demo tasks, bronze, silver, gold, quarantine, expanded roster and SEC records, public caches, saved valuations, reports, private inputs and exported artifacts in the supported paths. Linked files, pending journals and unknown file formats require review. Keep secrets outside these paths. The private archive is not encrypted by the application. Protect both archive and printed inventory hash independently.

The ledger retains the last recorded non-secret scheduler, role and budget settings. Keep the release ZIP, separately managed configuration and authorized original model files with the recovery plan. Model weights and secrets are excluded. Compare `expected-models.json` in the restored home with the new doctor inventory. Supply secrets and any approved settings independently. Restoration refuses an existing destination, stages checked copies, and engages all four pauses. Confirm hashes, reviews and outstanding reservations before switching. Resume only authorized scopes with `sh ./aegis ops resume assignments` and `sh ./aegis ops resume workers`. Leave paid inference and schedules paused.

## Source, dependencies and Docker

To recover history without a remote, run `git clone -b release/offline-v1 Aegis-1.0.bundle recovered-source`. Use `git clone --mirror Aegis-1.0.bundle recovered-history.git` to preserve all archived refs. The source ZIP and Git bundle omit private data and the dependency payload. The Linux ZIP adds the local wheelhouse. Keep the source tree layout intact. Compare release SHA-256 checksums before use.

For a future, separately authorized connected preparation session on a matching platform with CPython 3.12 and uv, use a clean source copy. Keep the resulting local assets private. These commands can access a package index and are never needed for an intact Linux kit.

```sh
cd Aegis-GitHub/aegis-capital
uv export --locked --format requirements-txt --no-emit-project --no-header --no-annotate --output-file ../../requirements.lock.txt
python3.12 -m pip download --only-binary=:all: --require-hashes --no-deps --dest ../../wheelhouse -r ../../requirements.lock.txt
cp ../../requirements.lock.txt ../../wheelhouse/requirements.txt
```

On native Windows use `py -3.12` and `Copy-Item`. For a populated Linux uv cache, `.venv/bin/python scripts/cache_wheels.py "$UV_CACHE_DIR" ../../wheelhouse` can rebuild local wheels from the matching locked development environment. The bundled Linux wheels were repacked from that cache after validation against installed versions and original RECORD file hashes. Archive hashes consequently differ from upstream wheel hashes. The kit uses its own pinned requirements hashes. Preserve third-party licenses and review redistribution rights separately.

Docker is an optional operations-only path. Build on a separately approved, provisioned staging machine using `docker compose build ops`. Transfer the image only after integrity verification. On a Linux staging host with Docker installed use

```sh
docker image save -o aegis-ops.tar aegis-ops:local
sha256sum aegis-ops.tar > aegis-ops.tar.sha256
```

On the offline Docker host, from the repository root with the approved image files and a securely injected `AEGIS_OPS_TOKEN`, use

```sh
sha256sum -c aegis-ops.tar.sha256
docker image load -i aegis-ops.tar
docker compose up --no-build --pull never -d ops
docker compose ps
docker compose stop ops
```

Keep its state volume private. Never share a live SQLite file between this mode and native operation. Use the [Docker recovery guide](Aegis-GitHub/aegis-capital/DEPLOYMENT.md#backup-and-recovery) for the ledger and back up the stopped volume separately. The original Pages source is preserved for deployment continuity. Use the authenticated local URL for offline operation. Never publish a release kit, a private home or a backup through Pages.
