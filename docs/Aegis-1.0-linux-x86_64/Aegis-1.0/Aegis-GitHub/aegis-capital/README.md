# Aegis Capital Intelligence

The [private Agent Operations Center](OPERATIONS.md) uses a separate OpenAI Agents SDK runtime and durable research queue.

The local demo uses only synthetic data. The public data-only dashboard is documented in the repository root.
Run the following commands from Aegis-GitHub/aegis-capital using Python 3.12 and uv on PowerShell or WSL. In this cloud shell first run `export UV_CACHE_DIR=/tmp/aci-cache`. Initial synchronization needs access to the package index or a populated cache.

```
uv sync --locked
uv run aegis doctor
uv run aegis init-db
uv run --offline pytest -q
uv run ruff check .
uv run aegis demo --offline
```

The demo prints the draft directory. Open ACI_Market_Intelligence_20250331.xlsx first. Use Directory to navigate and filter Company Explorer by issuer. ACI_Quarterly_2025_Q1.xlsx covers individual quarter returns. The outlook and SIM1–SIM5 Word files share the same valuation table inputs. Use manifest.json to identify the snapshot and files. The only supported demo cutoff is 2025-03-31T23:59:59Z. --dry-run prints environment and zero model cost without running analytics. The demo has no online mode.

## Repository map

- src/aegis/contracts.py and cli.py define validated settings, prototype messages and commands.
- providers.py supplies generated observations and independent authorized-file parsers.
- warehouse.py creates DuckDB tables from typed fixture frames and applies available-time SQL.
- finance.py implements metrics, valuation and paper execution checks.
- agents.py records analyst, CIO, challenge, risk and evidence decisions in SQLite.
- pipeline.py coordinates a writer lock, snapshots, audit and atomic draft staging.
- report.py writes native Excel tables and charts and editable DOCX.
- tests/ covers all slices. .github/workflows/test.yml specifies CI.
- MASTER_SPEC.md mirrors the uploaded specification. See PLAN.md, STATUS.md and METHODOLOGY.md.

## Source boundary

The offline demo has no provider network connections. For public SEC and Treasury ingestion, see the [root instructions](../../README.md). load_local(path, kind, authorized=True) requires the operator to independently confirm internal rights before parsing CSV or Parquet. These frames cannot enter the demo. Column contracts follow.

- Membership uses security, issuer, ticker, index_id, effective, until (nullable exclusive end), available_at, provider, confidence.
- Market uses security, session, available_at, open, high, low, close, adjusted, volume, currency (USD).
- Macro uses series, observation, vintage, available_at, value, unit.
- companyfacts(payload, accepted) accepts a parsed SEC-style facts object and an accession-to-timezone-aware acceptance mapping. The caller must supply verified timestamps. This parser has only synthetic contract tests.

Use UTC timestamps and ISO dates. Confirm provider terms, fair access and retention before implementing transport. No client exports. The local source registry disables all external sources.

## Recovery

With the runner stopped, copy data and outputs together to encrypted storage. Restore into a fresh directory with the matching source and lockfile. Rerun the demo to check draft hashes. For synthetic reconstruction, run in a clean checkout. Do not edit historical output or replace the manifest to force acceptance. Quarantine markers identify failed batches. Silver directories without a committed batches record are incomplete. Backups and recovery have not been operationally tested.

## Apache OpenOffice edition

Use Apache OpenOffice 4.1.17 on Linux with bundled Python UNO. Set AOO_PROGRAM to its program directory (this workspace uses /workspace/work/opt/openoffice4/program). Only process trusted local generator outputs. Run from the project root in Bash after the demo, using the printed run directory as RUN.

```
mkdir -p outputs/review
uv run python scripts/audit.py "$RUN" outputs/review/ACI_Review.xlsx
bash scripts/convert.sh "$RUN" outputs/openoffice
bash scripts/convert.sh outputs/review outputs/openoffice
```

The Q1 v1 review uses 10% WACC and 2% perpetual growth as fixed independent assumptions. It reconciles raw prices, sales-period cash flows, reported scenario outputs and quarter returns within absolute tolerance 1e-8. Terminal share equals discounted perpetuity divided by enterprise value. The review compares each model price with the cutoff close. Next-quarter OCF divided by revenue below the prior fiscal quarter triggers manual review. No probability or investment recommendation is implied. Derivative drafts are separate from the original manifest. The OpenOffice scripts require Apache's bundled legacy interpreter only for the local conversion process. No new service is installed.

See [private research setup](RESEARCH.md) for the daily price adapter, offline reviews, CSV import, IBM example and five-session ARIMA diagnostics. This workflow is separate from the synthetic OpenOffice demonstrations and the public data-only dashboard.

See [architecture](ARCHITECTURE.md) and [milestones](PLAN.md) for the agent upgrade. The original demo and financial reporting commands remain available.
