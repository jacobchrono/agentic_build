# Private Aegis deployment and recovery

**Offline Stable 1.0** · Follow the [offline runbook](../../OFFLINE.md) for the packaged edition. External calls are disabled by default. Connected procedures below apply only to a separately authorized development environment. The offline launcher always enforces local operation.

Use one trusted host, one private state directory and one version of the code. The console, scheduler and workers are independent processes. None needs Codex. Start with the console alone. Run inference, continuous scheduling or external requests only with the corresponding authorization. No command below publishes research or places an order.

## Choose a host

| Option | Infrastructure | Fixed cost | Usage-dependent cost |
| --- | --- | --- | --- |
| Windows or WSL | Python 3.12, uv, local encrypted disk. Keep WSL state on its Linux filesystem. | Existing machine, storage and backup provision | Power and local compute time. Sleep suspends work. |
| Docker on a workstation | Compose v2, BuildKit, Linux containers, persistent local volume | Workstation, Docker resources and applicable licensing | Power, backup growth and optional provider use |
| Private Linux server or VPS | One managed host, encrypted local disk, private SSH access, backups | Instance, provisioned disk and retained snapshots | Egress, excess storage, GPU hours if rented and provider use |
| Hosted model for selected roles | Existing application host and approved HTTPS access | Host and any contractual minimums | Input and output tokens, retries and separately licensed data |

For an initial low-concurrency pilot, allow roughly 2 vCPU and 4 GiB RAM for the application, plus storage for the image, growing traces, warehouse and backups. This is a sizing estimate. Measure before increasing concurrency. For local inference add RAM or VRAM for model weights, context and concurrent requests. Start at one worker. A small local model can exercise the pipeline and still produce unsupported claims. No performance or pricing guarantee is implied.

## Native Windows, WSL and Linux

Use the full checkout including the reviewed `docs/snapshot.json`. Run from the repository root. Keep an existing installation pointed at its current state. Starting on a new path creates a separate queue with separate budgets. Do not share SQLite WAL across hosts, network drives, synchronized folders or concurrent Windows and WSL runtimes.

In Bash on WSL or Linux, use a dedicated unprivileged account. Set these variables in each operator shell. Keep model credentials unset for local work.

```bash
cd Aegis-GitHub/aegis-capital
umask 077
export AEGIS_STATE="$HOME/.local/state/aegis"
export AEGIS_PROVIDER=local AEGIS_MODEL=qwen2.5-1.5b
unset OPENAI_API_KEY AEGIS_ALLOW_SPEND FINNHUB_API_KEY AEGIS_ROLE_PROVIDERS AEGIS_ROLE_MODELS
uv sync --locked
uv run --offline aegis-ops status
```

In the web shell only, enter a random password of at least 32 characters from a password manager. Use `operator` at http://127.0.0.1:3000. Keep Basic authentication inside loopback, an SSH tunnel or private TLS ingress.

```bash
read -rsp "Operations password: " AEGIS_OPS_TOKEN
export AEGIS_OPS_TOKEN
AEGIS_BIND=127.0.0.1 PORT=3000 uv run --offline aegis-ops serve
```

On native Windows use PowerShell 7.1 or newer with private NTFS permissions and disk encryption. Repeat the state, model and provider settings in each shell. Use a separate virtual environment from WSL.

```powershell
Set-Location Aegis-GitHub/aegis-capital
$env:AEGIS_STATE = Join-Path $env:LOCALAPPDATA 'Aegis\state'
$env:AEGIS_PROVIDER = 'local'
$env:AEGIS_MODEL = 'qwen2.5-1.5b'
Remove-Item Env:OPENAI_API_KEY, Env:AEGIS_ALLOW_SPEND, Env:FINNHUB_API_KEY, Env:AEGIS_ROLE_MODELS, Env:AEGIS_ROLE_PROVIDERS -ErrorAction SilentlyContinue
uv sync --locked
uv run --offline aegis-ops status
$env:AEGIS_BIND = '127.0.0.1'
$env:PORT = '3000'
$env:AEGIS_OPS_TOKEN = Read-Host 'Operations password' -MaskInput
uv run --offline aegis-ops serve
```

### Authorized local research

Use a trusted, preinstalled llama.cpp server with a compatible model file in the same network namespace as the worker. See [local model requirements](OPERATIONS.md#zero-api-cost-local-inference). Set `AEGIS_GGUF` to its absolute path. The following Bash command runs in its own terminal. For PowerShell use `llama-server.exe` and `"$env:AEGIS_GGUF"`.

```bash
llama-server -m "$AEGIS_GGUF" -t 2 -c 4096 -np 1 --port 8124 --host 127.0.0.1 --jinja -a qwen2.5-1.5b
```

For a controlled first run, inspect the queue, keep paid inference paused and process ready work. Use the same commands on Windows. `--once` exits when no task is immediately claimable. It can process multiple stages or assignments. Do not run it on an unfamiliar queue. Manual submits intentionally create new assignments.

```sh
uv run --offline aegis-ops status
uv run --offline aegis-ops pause paid
uv run --offline aegis-ops resume assignments
uv run --offline aegis-ops resume workers
uv run --offline aegis-ops submit IBM --kind weekly
uv run --offline aegis-ops worker --once
uv run --offline aegis-ops history
```

For authorized ongoing work run `uv run --offline aegis-ops worker` in a separate terminal. A supervisor should send SIGTERM and allow 260 seconds for shutdown. Use the Compose profiles below for restart on host reboot. The uv `--offline` flag controls dependency resolution only. The chosen model and data flags determine application network access.

## Scheduling

Use one scheduler per state directory. Once authorized, use the following to check one window. A single poll can enqueue jobs. Omit `--once` only to start continuous polling.

```sh
uv run --offline aegis-ops resume schedules
uv run --offline aegis-ops schedule IBM --daily-at 22:00 --weekday 5 --weekly-at 12:00 --quarter-day 1 --quarterly-at 12:00 --interval 900 --once
```

Times are UTC. Weekdays run Monday through Friday, `--weekday` uses Monday 0 through Sunday 6 and `--quarter-day` accepts 1–28 in January, April, July and October. Set a time option to `off` to disable that stream. Poll every 60–86400 seconds, with an interval short enough to catch the window before UTC midnight. There is no holiday adjustment or replay of missed calendar days. Repeated polls use one key per symbol, period and kind.

- Add `--watch-sec` only with approved SEC access. First success saves the accession baseline. A new 10-K, 10-Q, 8-K or amendment queues one filing review. Updated financials still require reconciliation.
- Daily research uses a frozen packet. To refresh quotes separately, inject `FINNHUB_API_KEY` only into the authorized scheduler and use the command below. Add the two market flags to the research schedule to combine both. The Finnhub adapter validates and stores weekday quotes for mapped dashboard symbols in the private state warehouse. It requests no premium candles. A failed refresh can retry at a later poll. Cached or duplicate observations can satisfy a check. See [provider entitlements](FINNHUB.md).
- Quotes never enter a research packet automatically. Scheduled reviews use the available snapshot and may be blocked for insufficient or stale data. Authorized manual local price attachments are documented in [Operations](OPERATIONS.md).

```sh
uv run --offline aegis-ops schedule IBM --daily-at off --weekly-at off --quarterly-at off --market-at 22:15 --authorize-quotes --once
```

## Resource controls

Without settings, inference is disabled. Explicit local mode defaults to zero spend and the following bounded limits. A custom `AEGIS_BUDGETS` must be a complete JSON object with integer fields in every window. Malformed values stop startup. Non-monetary limits must be positive. Workers and dispatchers must agree on model routes, rates, limits, policy and concurrency. A mismatch fails the task before inference.

```json
{
  "task":  {"micro_usd": 0, "tokens": 16000,   "tools": 3,    "seconds": 690},
  "day":   {"micro_usd": 0, "tokens": 256000,  "tools": 48,   "seconds": 3600},
  "month": {"micro_usd": 0, "tokens": 6000000, "tools": 1200, "seconds": 86400}
}
```

A task is one queue stage across attempts. Whole-assignment [policy limits](OPERATIONS.md#worker-configuration) also apply, including wall time from submission. The shared ledger reserves model cost and tokens before dispatch, counts SDK tool calls before invocation and reserves up to 230 wall seconds per attempt. Normal completion returns unused time. Days and months use UTC admission time. Old deployments have no retrospective runtime records. Unknown model usage remains held. Keep one configuration across the state directory. These limits cover research execution. Hosting, data requests and external provider billing need separate controls.

### Optional hosted roles

Use only after approval of cost, data retention and the material sent to the provider. Start with local defaults for routine roles. Use the following Bash settings for an approved hosted Challenge role, substituting a real, authorized model through `APPROVED_MODEL`. For all-hosted processing set `AEGIS_PROVIDER=openai` and `AEGIS_MODEL` to the authorized ID. Never send licensed prices or experimental issuer records through a hosted route.

```bash
export AEGIS_ROLE_MODELS="$(python3 -c 'import json,os; print(json.dumps({"Challenge":os.environ["APPROVED_MODEL"]}))')"
export AEGIS_ROLE_PROVIDERS='{"Challenge":"openai"}'
export AEGIS_BUDGETS="$(cat "$PRIVATE_BUDGET_FILE")"
export AEGIS_RUN_LIMIT="${APPROVED_RUN_LIMIT:?}"
export AEGIS_MONTH_LIMIT="${APPROVED_MONTH_LIMIT:?}"
export AEGIS_INPUT_RATE="${APPROVED_INPUT_RATE:?}"
export AEGIS_OUTPUT_RATE="${APPROVED_OUTPUT_RATE:?}"
export AEGIS_ALLOW_SPEND=YES
```

Use the JSON shape above with positive approved monetary limits in whole micro-USD. The month must equal `AEGIS_MONTH_LIMIT`. One USD equals 1,000,000 micro-USD. Round each per-token rate up to cover the most expensive assigned model. Estimate cost as input tokens × input rate plus output tokens × output rate. Require a separate provider-side ceiling. Estimates can differ from invoices. Dispatch needs no hosted key. Inject `OPENAI_API_KEY` through a secret manager only into the worker. Check `status` and run `uv run --offline aegis-ops resume paid` only after explicit approval, then start the configured worker. A paused paid switch also blocks mixed-worker claims. There is no automatic fallback.

## Docker and private Linux servers

From the repository root, use an approved Docker host with Compose v2. On a VPS use a dedicated account, SSH keys, firewall rules allowing only trusted SSH or VPN access, automatic clock synchronization, encrypted local storage and encrypted off-host backups. Provision Docker startup at boot. Keep the Compose project name and state volume stable. Docker administrators can inspect process environments and storage. Never share rendered Compose settings or environment dumps.

Inject `AEGIS_OPS_TOKEN` securely into the Compose shell. For example in Bash use `read -rsp "Operations password: " AEGIS_OPS_TOKEN` followed by `export AEGIS_OPS_TOKEN`. Use a clean environment without provider keys. The initial build needs the approved image and locked packages or a populated cache.

```bash
docker compose config -q
docker compose up -d --build ops
docker compose ps
docker compose run --rm ops status
```

Only the console starts by default. For remote use run `ssh -N -L 3000:127.0.0.1:3000 aegis@PRIVATE_HOST` from the client with your actual SSH destination. Open http://127.0.0.1:3000 locally. Never open ports 3000 or 8124 publicly. All containers run as UID 10001, drop capabilities and share the local `state` volume under `/state`. The read-only image includes the reviewed snapshot. Rebuild after replacing the approved snapshot.

For authorized continuous local processing on a trusted Linux host with the loopback model running, use the following. The optional worker override grants host networking so it can reach the host model. Keep the console and scheduler on the default bridge. Use native operation on Windows or WSL if host networking is unavailable. For a fully hosted worker with approved settings use `docker compose --profile inference up -d worker` without the override.

```bash
export AEGIS_PROVIDER=local AEGIS_MODEL=qwen2.5-1.5b
docker compose run --rm ops pause paid
docker compose run --rm ops resume assignments
docker compose run --rm ops resume workers
docker compose -f compose.yaml -f compose.loopback.yaml --profile inference up -d worker
docker compose run --rm scheduler submit IBM --kind weekly
```

Only with separate scheduling authorization, run the following. The default scheduler covers IBM using snapshot data without external polling. To customize, use a private Compose override for the scheduler `command` with the same `schedule` arguments as above. Never put a secret in that file. Only the scheduler receives the optional Finnhub key and only the worker receives the hosted key. The restart policy is `unless-stopped`.

```bash
docker compose run --rm ops resume schedules
docker compose --profile scheduled up -d scheduler
docker compose --profile inference --profile scheduled ps
```

## Monitor and review

`GET /health` is a minimal anonymous service and database-read probe. `uv run --offline aegis-ops status` and authenticated `GET /api/status` return the same private snapshot. Poll these from the private network. No external notification service is configured.

- Inspect task counts, expired leases, the last 20 terminal failures, open usage reservations and durable pause switches. The last worker configuration is historical. It cannot confirm that a worker is running.
- Scheduler status includes last poll time in Unix seconds, configuration and sanitized per-symbol errors. `unknown` means no record. `once` and `stopped` indicate no continuous poller. Active heartbeats become stale after twice the polling interval plus 150 seconds.
- Day and month alerts start at 80% of the last worker limits. Check recent refusals and unsettled reservations before resubmitting. Data alerts evaluate each symbol's latest research packet against existing freshness and risk gates. Quote monitoring checks enabled symbols for missing, future or over-four-day-old source times.
- Inspect `uv run --offline aegis-ops verify RUN_ID` and the exact private draft. A trusted human can use `uv run --offline aegis-ops approve RUN_ID ARTIFACT_SHA256` interactively only after review. Reconciliation, risk, audit, compliance and human checks remain mandatory. Review records an exact hash. External release is outside the application.

## Emergency stop and restart

Run against the live state path. These controls work without model credentials. Use any individual switch or `all` for the atomic emergency stop.

```sh
uv run --offline aegis-ops pause all
uv run --offline aegis-ops status
```

| Individual command after `aegis-ops` | Effect |
| --- | --- |
| `pause paid` | Refuse new paid reservations and claims by hosted or mixed workers |
| `pause schedules` | Stop new scheduled research and quote polls |
| `pause assignments` | Reject all new research submissions, including scheduled ones |
| `pause workers` | Stop new claims and let current stages finish |

Use Ctrl+C in each native foreground terminal or SIGTERM for managed workers and schedulers. Stop the model server separately. In Docker run the following from the repository root. Preserve the volume and never use `down -v`.

```sh
docker compose run --rm ops pause all
docker compose --profile inference --profile scheduled stop -t 260 scheduler worker ops
docker compose run --rm ops status
docker compose --profile inference --profile scheduled ps
```

Already admitted external calls may finish and incur charges. For an incident, revoke the provider credential, block egress and remove spending authorization from the service environment. Pauses persist after restart. Resume individual switches only after inspection. Restart on the same disk and with the same execution configuration. Workers renew 240-second leases every 40 seconds. An expired stage retries with a fresh lease and backoff, up to three attempts within remaining budgets. Completed stages and child handoffs are atomic. External calls may repeat after a crash. Investigate unresolved charges and failed tasks before submitting again.

## Backup and recovery

Use a fresh destination on private encrypted storage outside Git. The online SQLite copy includes execution records, events, frozen evidence, report artifacts, review hashes, reservations, timing, controls, SEC baselines and recorded non-secret worker and scheduler configuration. An optional trusted `reader.html` is copied separately. Pause changes to this file during backup. Prefer a drained system for migration. Keep the exact application commit, non-secret deployment settings and separately managed secret references with the recovery plan. Credentials and spending authorization must be reissued independently.

```bash
umask 077
export ARCHIVE="$HOME/.local/share/aegis-backups/$(date -u +%Y%m%dT%H%M%SZ)"
uv run --offline aegis-ops backup "$ARCHIVE"
uv run --offline aegis-ops restore "$ARCHIVE" "$ARCHIVE-recovery"
AEGIS_STATE="$ARCHIVE-recovery" uv run --offline aegis-ops status
AEGIS_STATE="$ARCHIVE-recovery" uv run --offline aegis-ops history
```

On Windows use private absolute paths with the same `backup` and `restore` arguments and set `$env:AEGIS_STATE` to the recovered path in a fresh shell for verification. In Docker use a private backup directory writable by UID 10001, for example `/srv/aegis-backups` on a prepared Linux server. Use a unique snapshot name in place of `drill-01` on later runs.

```sh
docker compose run --rm -v /srv/aegis-backups:/backup ops backup /backup/drill-01
docker compose run --rm -v /srv/aegis-backups:/backup ops restore /backup/drill-01 /state/recovery-01
docker compose run --rm -e AEGIS_STATE=/state/recovery-01 ops status
```

The manifest checks SHA-256, SQLite integrity, foreign keys and evidence and artifact digests. Protect it independently against tampering. Restore requires a new directory and activates all pauses before exposing the restored state. Compare run counts, specific report hashes, approvals, configuration and outstanding holds with the original. The backup never applies the recorded environment. Stop the original services before switching all processes to the restored path. In Compose set `AEGIS_STATE=/state/recovery-01` for **all three** services via a private override and use that override for later commands. Avoid running two copies of a queue.

Back up the private DuckDB catalog and its bronze, silver and quarantine directories, `expanded/` coverage records, input files and standalone exports separately while writers are stopped and only as licensing permits. Restore those together before dependent work. Quote check markers reset on restore. Rotate encrypted backups off-host and repeat the drill after upgrades.

The offline regression command is `uv run --offline pytest -q tests/test_infrastructure.py tests/test_operations.py tests/test_web.py tests/test_committee.py`. See [handoff and validation limits](STATUS.md#private-infrastructure-readiness).
