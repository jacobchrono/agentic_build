# Private Agent Operations Center

**Offline Stable 1.0** · Follow the [offline runbook](../../OFFLINE.md) for the packaged edition. External calls are disabled by default. Connected procedures below apply only to a separately authorized development environment. The offline launcher always enforces local operation.

Start with the [deployment and recovery runbook](DEPLOYMENT.md) for Windows, WSL, Docker, Linux, budget setup and emergency stops.

Run the web service, scheduler and workers separately from GitHub Pages. All three use the same local state directory. A fresh installation has no recorded agents, drafts or usage. Git does not contain customer research, price series, keys or live traces.

## Start a local console

From the repository root with Docker Compose v2 and BuildKit, run

```sh
export AEGIS_OPS_TOKEN="$(openssl rand -hex 32)"
docker compose up -d --build ops
docker compose ps
docker compose run --rm ops history
```

Use the password from your environment and username `operator` at http://127.0.0.1:3000. Keep it in a password manager. Browser Basic authentication requires HTTPS beyond loopback. All research endpoints are read-only and authenticated. The unauthenticated health endpoint returns service status only. The optional private reader appears only when a trusted reader.html has been placed in the shared state directory. The trace download includes raw unverified model statements, review flags, receipts, exact model inputs, source hashes and the private artifact. Do not publish it.

The build uses an allowlist and includes only the locked Python project and reviewed public snapshot. On a network with a custom trusted CA, build first with `docker build --secret id=ca,src=/etc/ssl/certs/ca-certificates.crt -t aegis-ops:local .` and omit --build from Compose. The CA is mounted for the build step only.

## Inspect the command center

To run just the private FastAPI console from the Python project directory, set a unique `AEGIS_OPS_TOKEN` in the environment through your password manager. Use the same private `AEGIS_STATE` as the operator CLI. The default is the local `data` directory. Application login is mandatory, including on loopback. Run the following in Bash.

```sh
cd Aegis-GitHub/aegis-capital
uv sync --locked
unset AEGIS_OWNER_PREVIEW
AEGIS_BIND=127.0.0.1 PORT=3000 uv run --offline aegis-ops serve
```

Sign in as `operator` at http://127.0.0.1:3000. This command starts only the web service. It never submits assignments or starts inference. A new database shows an empty workspace. Use **Refresh** for an immediate check. An open, visible tab checks every 15 seconds. All times are UTC. An active lease indicates work claimed within the lease window. It cannot establish worker health. Expired leases are shown separately until the queue handles recovery.

**Operational records** includes queued, active and historical assignments. **Offline demonstrations** isolates the existing mock provider and SDK fixtures marked by the synthetic model or synthetic price source. This is explicit record metadata. An unmarked local run cannot be distinguished from a real local execution. Demo data is never seeded into the service. When only demo records exist, the console selects that source and displays a warning.

| View | How to interpret the records |
| --- | --- |
| Overview | Filter assignments by status, ticker, model or run ID. Completed counts include sealed drafts, even when blocked. Blocked counts include expired leases. Pending approvals require successful reconciliation, no current gate issues and no open reservations. Recent failures show the latest failed attempt or retry for up to five runs. |
| Agent directory | Select a recorded role to see task assignments, model overrides, requested models, receipts, evidence flags and reviewer votes. A vote concerns an assignment. There is no individual performance score. |
| Workflow | Select a task to inspect the recorded parent, child handoffs, requests, tools, revisions, dissent and vetoes. Follow the task events link to see all attempts. |
| Activity timeline | Filter by event type, agent and task. Events are ordered by timestamp and then event ID. Expand an event to see the raw, unverified record. |
| Evidence | Follow a citation from a finding to its tool response. Match the field, classification and value against the frozen packet. A match cannot establish the truth of a model interpretation. Historical control blocks retain the recorded date-sensitive check. |
| Committee | Compare original positions, challenge, revision and dissent with risk, audit and compliance votes. A reconciled trace may still fail investment review. No separate dissent resolution or human rejection event is inferred. Review records are bound to an artifact hash. A prior review remains visible even if freshness checks later block the draft. |
| Resources | Compare task, tool, token, revision, time and monetary allowances with current usage. Pending reservations consume capacity. Closed runs show unused capacity for audit only. A missing policy or receipt is unavailable. Hosted settlements use operator rates. Provider invoices and local compute expense are unavailable. The shared UTC month includes all database reservations and estimates, irrespective of view. Set the same `AEGIS_MONTH_LIMIT` in the web environment as on the workers to show the cap. New submissions also pin the configured limits in their private event ledger. |
| Archive | Open reviewed, blocked and pending drafts with their evaluations and evidence. Download a private text report only if the trace reconciles and any recorded approval matches. Raw JSON traces include unverified and potentially unsupported statements. A blocked draft is not a human rejection. |

The authenticated read-only endpoints `GET /api/overview` and `GET /api/runs/{run}/inspection` use the existing SQLite records and verification logic. Summary caching expires on database changes, lease expiry or a new UTC day. An integrity failure excludes the affected record from summary totals and raises a warning. Keep all traces and downloads out of Git and Pages. Approvals remain restricted to the existing interactive CLI.

Run `uv run --offline pytest -q tests/test_web.py tests/test_operations.py tests/test_committee.py` to verify access, fixture replay, claim checks, usage holds and review controls. Tests use isolated stores and no paid services.

## Zero API cost local inference

For local inference use Python on the host or the optional Linux worker network override described in the runbook. Isolated containers have their own loopback address. From Aegis-GitHub/aegis-capital run `uv sync --locked`. Start a trusted llama.cpp server separately using a local model that supports constrained JSON output and token receipts. One tested configuration used llama.cpp b13267 with the [Qwen2.5 1.5B Instruct GGUF](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF) Q4_K_M file, SHA-256 `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e`. The server and model are external dependencies. This small model is useful for testing, with material factual errors observed during evaluation.

```sh
llama-server -m /path/to/qwen.gguf -t 2 -c 4096 -np 1 --port 8124 --host 127.0.0.1 --jinja -a qwen2.5-1.5b
```

Use these settings in the operator and worker shells. Keep the state folder private.

```sh
export AEGIS_PROVIDER=local AEGIS_MODEL=qwen2.5-1.5b
uv run aegis-ops submit IBM --kind weekly --prices demo
uv run aegis-ops worker
```

The demo price option explicitly contacts Alpha Vantage for the IBM example. Omit --prices for a snapshot-only run with a valuation block. For authorized local research, --prices also accepts a CSV path or daily with ALPHAVANTAGE_API_KEY. See [RESEARCH.md](RESEARCH.md). In another terminal run `uv run aegis-ops history`, `uv run aegis-ops trace RUN_ID` or `uv run aegis-ops serve` with AEGIS_OPS_TOKEN set. The original synthetic `uv run aegis demo --offline` is independent of these commands and does not call an LLM.

## Independent research and review

New runs use committee-4. Reproduce the offline evaluation with `uv run --offline pytest -q tests/test_committee.py -k contradictory_committee`. The test replaces the SDK runner, uses the existing IBM snapshot with a synthetic price fixture, and writes to a temporary database. It contrasts positive trailing growth with short-term liquidity pressure. A deliberately incorrect numerical claim must prevent sign-off even when every model reviewer votes to pass.

Read the private trace under `artifact.research` for flags by stage, disagreements and the revision record. Each citation names a field in the run's tool results. For example, `liquidity.current_ratio` is calculated and `liquidity.cash_usd` is observed. The snapshot and tool hashes identify their exact versions. Verify numeric values there. Free text is unverified interpretation. A stress input is an assumption. A stress output is a calculation conditional on that assumption.

Challenge sees only the mandate, company and its own independently retrieved evidence. Qualifying downside examples are a current ratio below unity, debt above cash, a negative drawdown or an illustrative stress value below the reference price. These checks identify questions for review. They do not establish insolvency, predict losses or set portfolio limits. Missing independent counterevidence blocks sign-off. All roles share a frozen packet, so separate tools do not imply separate upstream sources.

A revision must add a previously uncited field and explain the change. Acknowledging an error does not erase the original flag. Correct the input or process and rerun for a new review. Exact value and category matching cannot prove that prose follows from a citation. Repetition checks normalize case, spacing and punctuation. Paraphrases, indirect claims and some numbers written in words can escape detection. A human must read the complete record.

### Worker configuration

Use the same configuration for submission, scheduling and all workers. New submissions pin the non-secret settings. The first planning task records the policy. A conflicting policy on resume fails closed. Finish active older runs with their original worker before upgrading. Completed committee-1 through committee-3 traces retain their existing verification paths.

| Environment variable | Default | Effect |
| --- | --- | --- |
| `AEGIS_ROLE_MODELS` | `{}` | JSON map of case-sensitive role names to model IDs. Unlisted roles use `AEGIS_MODEL`. |
| `AEGIS_ROLE_PROVIDERS` | `{}` | Optional local or openai overrides. Each override needs a corresponding role model. |
| `AEGIS_BUDGETS` | Bounded local defaults | Task, UTC day and UTC month limits. See [format and authorization](DEPLOYMENT.md#resource-controls). |
| `AEGIS_MAX_TASKS` | 16 | Total tasks, including optional evidence and follow-up. The mandatory route needs 14. |
| `AEGIS_MAX_TOOLS` | 12 | Tool invocations including retries. The mandatory route needs 10. |
| `AEGIS_MAX_TOKENS` | 64000 | Total SDK input and output tokens. Pending calls hold their conservative reservation. |
| `AEGIS_MAX_SECONDS` | 3600 | Wall time from submission, including queue wait. |
| `AEGIS_MAX_REVISIONS` | 1 | The mandate permits one rebuttal. Zero prevents completion and cannot skip the gate. |

For example, `export AEGIS_ROLE_MODELS='{"Challenge":"critic-local","Audit":"audit-local"}'` selects two illustrative IDs on the configured provider. Confirm that the same endpoint serves those IDs. The local endpoint remains loopback only. A single-model server can ignore model names. Inspect the serving configuration before claiming model diversity. For authorized hosted use, configure rates conservatively for the most expensive assigned input and output tokens. Changing a provider requires an explicit role mapping or global provider change. Spending needs separate authorization.

## Hosted inference and automation

Hosted OpenAI access needs a separate, approved API account. Never substitute a market-data key. Verify model support for structured Chat Completions, temperature zero and the token limit. Set AEGIS_PROVIDER=openai and AEGIS_MODEL explicitly. Inject OPENAI_API_KEY via a runtime secret manager. Only after authorization supply the complete AEGIS_BUDGETS JSON and set AEGIS_ALLOW_SPEND=YES, positive AEGIS_INPUT_RATE and AEGIS_OUTPUT_RATE in **whole micro-USD per token** rounded up for the model, plus AEGIS_RUN_LIMIT and AEGIS_MONTH_LIMIT in whole micro-USD. One US dollar equals one million micro-USD. Rates are operator estimates. Validate pricing and set a separate provider-side ceiling. No hosted price attachment is allowed.

The engine reserves a conservative byte bound for the prompt and schema plus framing and up to 320 output tokens for cited answers or 180 for routing decisions before each call. It settles from SDK usage. Unknown receipts retain the reservation. The UTC calendar month tracks all runs in one state database. Never split workers across separate databases to enforce a common cap. Set the same AEGIS_CONCURRENCY (1 through 8, default 1) on all workers. Unset paid configuration after testing.

Start only authorized services. `docker compose --profile inference up -d worker` runs a worker. `docker compose run --rm scheduler submit IBM --kind weekly` creates a job. The scheduled profile starts the optional IBM-only scheduler using the checked snapshot. SEC polling and market capture require separate flags. Override its command to select a reviewed universe. Locally use `uv run aegis-ops schedule IBM MSFT --watch-sec --once` to poll once, or omit --once to check every 15 minutes. A poll may enqueue billable work when hosted workers are running. Schedules are UTC, use the current reviewed snapshot without a price and make no holiday adjustment. See [ARCHITECTURE.md](ARCHITECTURE.md). A new filing prompts review of the accession and available evidence. Refresh and reconcile the financial snapshot manually before drawing conclusions. No provider supplies automatic earnings timestamps here.

## Recovery, approval and deployment

Keep /state on encrypted persistent storage. Follow the [backup and restore drill](DEPLOYMENT.md#backup-and-recovery) and periodically restore to private staging. After a crash restart the service against that same storage. Expired tasks retry with a new fenced lease. Finished tasks are retained. An interrupted call can be charged twice on retry. Investigate failed runs in the trace before submitting a new run. No replay changes the original record.

Read the filing evidence, verify model language, compare cash-flow and price dates and reconcile all valuation inputs. A human with local shell access can run `uv run aegis-ops approve RUN_ID ARTIFACT_SHA256` at a terminal to record review of an eligible exact digest. Vetoes, stale inputs, changed artifacts and unverified numerical claims block review. Local operator identity assumes a trusted OS account. No command publishes advice or executes orders.

Two deployment options, neither provisioned here, are a single private VM running Compose on an encrypted attached disk, or a single-replica Kubernetes StatefulSet with web, worker and scheduler containers sharing one local ReadWriteOnce volume in one pod. Terminate TLS at an authenticated private proxy, restrict ingress to the operations team and allow outbound traffic only to approved data and model services. Inject secrets only into the process that needs them. Exclude data and responses from proxy logs. Monitor disk space, stuck jobs, queue age and reserved spending. Avoid network filesystems for SQLite WAL. Multi-host scaling requires replacing the queue, fencing and accounting transactions with a shared database design first. Keep the Pages deployment rooted in docs/.

## Private coverage

### Dated index rosters

Use this workflow for an authorized combined SP500 and DJIA roster. Keep CSVs, reports, caches and market files in private storage outside Git and Pages. Verify the vendor's use and retention terms before passing `--authorized`. The flag records the operator's choice to proceed. It cannot establish official index completeness.

Supply a UTF-8 CSV with the following header. Only the last two columns are optional.

```csv
security,issuer,ticker,index_id,effective,until,available_at,provider,confidence,name,sector,industry,cik,action,action_date
```

- Use a stable ID for each security and a separate stable issuer ID shared by that company's classes. Use uppercase SEC ticker spelling, including hyphens. Supply a CIK of up to ten digits or leave it blank for lookup. The SEC listing and submissions must agree. Keep identifiers consistent across snapshots.
- Use one row per security, index and interval. Set `index_id` to `SP500` or `DJIA`. Dates use YYYY-MM-DD. Effective is inclusive and until is exclusive, with blank until for an open interval. Close and reopen intervals for ticker or name changes. Keep the same security ID for a continuing share class. For current-only data, use the snapshot date as the first known date without inferring earlier membership.
- Supply a timezone-aware ISO timestamp in `available_at`, the provider name, confidence in (0, 1], and company name. Use the actual knowledge timestamp. Rows unknown by the end of the as-of day in UTC remain inactive. Supply sector and industry where licensed. Blank industry can fall back to the SEC business classification. The registry flags missing fields.
- Supply an action description and date together. For `delisted` or `merged`, the action date must close the interval. Retired rows stay in history. Action metadata does not adjust prices, infer successors or reconstruct delisting returns. Current SEC listings cannot establish historical identity for retired tickers.

From the repository root in Bash with Python 3.12, set the path and date to match your source. The first command previews the import without writing. The second saves an immutable snapshot and captures its ID.

```bash
cd Aegis-GitHub/aegis-capital
uv sync --locked
set -o pipefail
ROSTER=/private/constituents.csv
AS_OF=2025-12-31
uv run --offline aegis-ops coverage --import-roster "$ROSTER" --as-of "$AS_OF" --authorized --dry-run
SNAPSHOT=$(uv run --offline aegis-ops coverage --import-roster "$ROSTER" --as-of "$AS_OF" --authorized | python -c 'import json,sys; print(json.load(sys.stdin)["snapshot"])')
echo "$SNAPSHOT"
uv run --offline aegis-ops coverage --refresh "$SNAPSHOT" --online --dry-run
```

After confirming the roster, request scope and SEC contact configuration, run the full private SEC refresh and inspect the coverage report. The uv offline flag governs dependency resolution. Only the application flag `--online` enables downloads. Omit it to use saved captures and existing public records only.

```bash
uv run --offline aegis-ops coverage --refresh "$SNAPSHOT" --online --workers 2
uv run --offline aegis-ops coverage --report "$SNAPSHOT"
```

Optional market inputs require separate rights. Append `--market /private/daily.parquet --authorized` to the refresh for an authorized CSV or Parquet file. The Market schema uses `security,session,available_at,open,high,low,close,adjusted,volume,currency` with stable security IDs, USD and UTC timestamps. A malformed market file fails the batch. The registry retains per-security availability counts and date ranges. Keep the source file for the actual observations.

For authorized US quotes, inject `FINNHUB_API_KEY` into the environment as described in [FINNHUB.md](FINNHUB.md) and append `--quotes --authorized` to the online refresh. Confirm symbol compatibility and quota with the provider first. This path uses validated SEC mappings and the private Finnhub warehouse. It never requests premium candles. The registry also detects existing Finnhub daily and quote data by ticker and CIK. Availability does not guarantee freshness. Review market errors even if older rows exist.

### Checkpoints, registry and exclusions

Repeat the refresh command after interruption. One to four workers process bounded batches. SEC requests remain serialized through the existing rate-limited adapter. Each UTC day has a listing, submissions and Company Facts cache shared by CIK, plus normalized ticker checkpoints. Same-day refreshes reuse verified captures and fetch missing inputs. An interrupted online run can resume across one UTC midnight. A later fresh batch rechecks the roster against new SEC data. The SEC endpoints return full issuer documents.

Under `$AEGIS_STATE/expanded/onboarding` (default `data/expanded/onboarding`), `rosters/<snapshot>.json` preserves membership vintages and receipt times. The latest completed results for that ID are in `registries/<snapshot>.json`. Review `quarantine/<snapshot>.json` for invalid rows. Correct the source and reimport to create a new version. Reuse the same snapshot ID to retry missing captures.

The report counts active, known, structurally eligible securities before SEC checks, distinct roster issuers, validated securities and distinct validated CIKs. It separates inactive rows, exclusions, missing fields and market availability by index and for the deduplicated union. No external index denominator is assumed. As-of dates select membership. Financial captures have their own timestamps and cannot establish point-in-time history for a backtest.

Only the latest dated completed roster refresh supplies new private research symbols. Combine both indexes in one file for concurrent coverage. Private evidence remains experimental and subject to existing vetoes. Historical versions remain accessible by snapshot ID. The public eligibility flag applies exclusively to previously published statement versions reused offline. No roster, quote, new issuer or refreshed statement is exported to Pages. Unsupported SEC tags, ambiguous mappings, failed accounting checks and insufficient history need review. The legacy single-column workflow below remains separate.

### Legacy symbol lists

Use `uv run aegis-ops coverage --online` for the selected additional US-listed companies. To use your authorized S&P 500 or DJIA constituent list, add `--roster /path/to/list.csv` with a single **symbol** header, unique uppercase SEC tickers and at most 600 rows. Index licenses, share-class mapping, vintage and rebalancing are the operator's responsibility. The SEC listing verifies a ticker and CIK only. Keep your roster outside Git. Public snapshot issuers retain their existing mappings.

The first collection contacts the SEC sequentially and can take several minutes. Run one collection at a time with an appropriate contact in public_sources.py. For replay, repeat with the same roster and omit --online. Each refresh replaces the active local coverage index. Archive the expanded/ folder before a refresh if you need prior source bytes. Inspect excluded symbols and reasons in the resulting JSON. Only successfully normalized companies join submit and schedule. Their evidence is rebuilt from hash-checked captures at queue time. The static Pages snapshot does not change. Pending issuer review, these private observations cannot support a valuation or sign-off. The standalone Finnhub CLI retains its original symbol allowlist.

## Check a completed run

Run `uv run aegis-ops verify RUN_ID` against a finished draft. The command checks digests, recalculates the financial evidence, follows the recorded delegation decisions and verifies task completions, model responses, tool permissions and usage receipts. It reports current review flags separately from the historical record. Compare the reported SHA-256 with the artifact in the private trace. A successful lineage check does not establish that any model interpretation is correct. Missing receipts, unverified numeric commentary and vetoes prevent sign-off. The checks assume a trusted local database. They do not authenticate a malicious rewrite of an entire record.

A live integration test requires a real model. Start the local server, submit the weekly IBM example and run a worker as above. Inspect the issuer evidence, challenge, CIO reconsideration, revision, assessment, independent reviews and final private draft. In another terminal run verify and save the full observable trace with `uv run aegis-ops trace RUN_ID > data/live-trace.json` using a unique filename. The route, token counts, review outcome and wording can vary. Neither pytest nor CI starts the inference server.

In the Committee report tab select **Private report** to download the verified text rendering. The web service reruns the trace checks before exporting. Blocked reports state why and retain deterministic figures. Source IDs are repeated at the end. The raw JSON download is available separately, including for partial and failed runs.
