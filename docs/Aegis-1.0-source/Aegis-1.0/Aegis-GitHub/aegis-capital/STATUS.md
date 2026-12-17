# Current handoff · 2026-12-17

## Aegis 1.0 Offline Stable

The local branch `release/offline-v1` preserves the clean `fd8dc3c` baseline in a separate checkout. Start with [OFFLINE.md](../../OFFLINE.md). See [acceptance evidence and limitations](../../ACCEPTANCE.md) and the [source register](src/aegis/source_policy.csv). The launcher, local dependency packaging, network boundary, adapters, private FastAPI library, coverage inventory, recovery commands, tests and operator documentation changed. The Pages tree and original checkout remain intact.

Verified a fresh Linux x86-64 installation from 70 cached wheels, the 56-company financial dashboard, deterministic analytics, mock committee, cold backup and authenticated Chromium before and after restore. The full suite returned 142 passes and one adapter error. After correcting the PriceError contract, all 39 affected tests passed. All 143 tests passed across the runs. No live financial retrieval, deployment, paid use or enabled service.

The host rejected the unprivileged user namespace mapping and a second isolated-network attempt lacked permission. Host-level disconnection needs an isolated test machine. Application guards, browser interception and connection tracing were verified independently. Windows, WSL2 and Docker startup still need target verification. No local GGUF or server was available. Preserve authorized private records separately from the Git bundle and source ZIP.

Run commands from Aegis-GitHub/aegis-capital with Python 3.12. See [OPERATIONS.md](OPERATIONS.md) for local inference, private trace download, replay, controls and deployment. The static dashboard, deterministic demo and private model runtime are separate. No agent service runs on Pages.

## Private infrastructure readiness

Implemented locally on `feat/private-operations-readiness`. The existing operations CLI, scheduler, SQLite queue, Agents SDK routing, evidence verification, FastAPI status and Compose profiles now support private single-host operation. See the [deployment and emergency runbook](DEPLOYMENT.md) for exact activation commands, platform tradeoffs, costs, backup scope and restore drills.

The acceptance checks cover configurable calendar and filing triggers, authorized quote refresh, idempotency, crash recovery, graceful drain, task and UTC day/month limits, mixed-provider authorization, durable stops, mandatory login, evidence integrity and human review. Backups restore the ledger, sealed reports, approvals, optional reader and recorded non-secret settings to a new directory with every switch paused. The old owner-preview authentication bypass has been retired.

Verified with 52 focused checks and a full offline run of 130 passing tests with 162 dependency warnings. Ruff, both Compose configurations, dashboard JavaScript syntax and the unchanged 56-company Pages tree passed inspection. A temporary native CLI and loopback FastAPI drill verified a restored queued assignment, anonymous health, rejected anonymous status and authenticated status. The service was stopped. No live provider use, paid inference, continuous scheduler, deployment or publication.

Windows, WSL and VPS procedures are documented. Docker image startup was not exercised because the offline image cache was empty. The private warehouse and exported files outside the ledger and reader require separate backup. Budget accounting uses operator rates. Already admitted calls can finish or repeat after a crash. The optional Linux loopback override grants the worker host networking. No production credentials or active services were provisioned.

## Development workflow

[AGENTS.md](AGENTS.md) now defines the sprint format, resource limits, authorization rules and two-attempt blocker policy. This documentation update changes no runtime behavior. Verification covers the Markdown changes and local link targets. The offline application suite was skipped because only instructions and handoff text changed.

## Reliability and security audit

See the [ranked technical debt register](TECHNICAL_DEBT.md) for the baseline, affected files, reproducible checks and remaining authorization decisions. Three local fixes on `fix/reliability-audit` protect operations state paths, restrict exported source metadata and harden Treasury XML handling. Validated with 107 passing offline tests, 162 dependency warnings, 87.8% measured Python line coverage, clean default Ruff checks and local Chromium checks of both interfaces. Public files and dependencies remain unchanged. Optional security and complexity checks still flag review items. No deployment or live inference.

## Private command center

The existing FastAPI application now serves eight read-only views from the task store. See [console instructions and record semantics](OPERATIONS.md#inspect-the-command-center). Changes are confined to the operations store reader, console projections, web service, existing HTML/CSS/JavaScript, web tests and operator documentation. The assignment covers observation, inspection and authenticated retrieval. Queuing and approvals remain CLI functions.

Verified with 26 targeted tests, 102 passing offline tests (162 dependency warnings), Ruff and a JavaScript syntax check. Authenticated headless Chromium at 1440 and 390 pixels exercised all eight views, an empty operational history, assignment search and refresh, role inspection, task and event filters, citation links, blocked findings and both downloads. Wide financial and receipt tables scroll within their cards. Browser checks used temporary records from the existing mocked committee and synthetic SDK fixtures. No inference, persistent worker, scheduler, public dashboard change or deployment. The test web service was stopped.

The console distinguishes active leases, historical records and explicitly marked demonstrations. It cannot prove worker liveness, identify unmarked simulations, infer a human rejection, or supply provider invoices and agent scores. The local implementation is on `feat/private-command-center`. Start with `uv run --offline aegis-ops serve` after setting private credentials as documented.

## Offline company valuation

Run `uv run --offline aegis value --example --evaluate` from this directory. [Valuation inputs and reproducible results](VALUATION.md) document the ledger, core financial metrics, historical beta, CAPM, WACC, comparables, two terminal methods, three scenarios and sensitivity grid. New committee packets expose additional verified trailing metrics through the existing financial tool. The price study stays separate from DCF. No hosted inference, new market downloads, publication or deployment occurred.

Verified with eight valuation tests and 98 passing tests in the full offline suite (162 dependency warnings). Ruff passed. The synthetic example generated 139 ledger entries and matched the independently calculated USD 33 perpetual-growth base case. AAPL statement-only and JPM sector-restriction smoke checks ran against the existing snapshot. Real market valuations still require dated, authorized inputs. Specialized financial-sector valuation and predictive superiority remain unverified.

Delivery is local on `feat/valuation-framework`. Automatic review blocked the GitHub upload pending repository and content authorization. The separate chat output directory was read-only in the sandbox and denied creation with escalation. A writable output mount would enable separate attachments. The tested code, documentation and private example remain in the workspace.

## Private constituent onboarding

[Import and refresh instructions](OPERATIONS.md#dated-index-rosters) cover the dated Membership CSV, snapshot IDs, optional market inputs, batch recovery and coverage report. The existing private coverage CLI now joins stable security IDs to SEC issuers, validates statements and quarantines failures. No public files changed. No official roster was supplied or verified.

Verified with 39 targeted tests, the full offline suite (90 passed, 141 dependency warnings), Ruff and a one-record offline CLI smoke test using synthetic membership. Tests covered the 56 published companies, a 550-row synthetic roster, an interrupted batch, two share classes sharing one CIK, a broken balance sheet and mocked Finnhub quotes. No live provider calls, deployment or index-wide download. Production roster quality, historical delisting returns, vendor entitlements and actual index coverage remain unverified. Reproduce with `uv run --offline pytest -q tests/test_onboarding.py`.

## Independent committee review

Implemented committee-4 in the existing private SDK workflow. Roles cite their own tool results. The first challenge is blind to proposed conclusions. The record preserves dissent, the original and challenged findings, the requested revision, newly cited evidence and its justification. The verifier rechecks citations, blind context, policy and vetoes. Role-specific models are optional. See [operator instructions, evaluation and limits](OPERATIONS.md#independent-research-and-review).

Verified offline with 22 targeted tests, 82 passing tests in the full suite (141 dependency warnings) and a clean Ruff check. The deterministic evaluation used mocked SDK responses. A false numerical assertion blocked human approval despite passing model votes. A repeated revision suppressed further optional delegation. Each reviewer veto was tested independently. No hosted calls, persistent services or deployment. Actual model independence, semantic accuracy and improvement over the prior local experiment remain unverified. Run `uv run --offline pytest -q tests/test_committee.py -k contradictory_committee` to reproduce.

## Private Finnhub ingestion

Implemented the opt-in [Finnhub CLI](FINNHUB.md) for mapped US quotes, profiles, 52-week ranges and incremental premium daily candles. The adapter uses the existing source registry, writer lock, DuckDB catalog and bronze/silver storage. SEC statements and public exports are unchanged.

Verified with 22 targeted tests and 70 passing tests in the full offline suite (141 dependency warnings). Ruff passed. Mock responses and synthetic fixtures covered authentication, throttling, entitlement gates, missing and stale data, duplicate and invalid observations, cache reuse and incremental storage. A two-symbol dry run required no key. No live API calls, paid usage, deployment or universe download. Account access and redistribution rights remain unverified. Historical split revisions require separate reconciliation. Start with `uv run --offline aegis finnhub IBM --dry-run`.

## Verified

- The public Overview shows issuer bonds by maturity and fixed coupon for 55 companies, and separately labeled asset-backed note groups for Tesla. The Treasury page compares two dates with grouped bars across 11 maturities. The historical chart and statement snapshot are unchanged. See the [bond methodology](METHODOLOGY.md#company-bond-sample) for coverage and refresh instructions.
- The December 14 private runtime checkpoint passed Ruff and 49 offline tests locally. The 141 warnings were dependency deprecations. The original synthetic DuckDB demo generated two XLSX and six DOCX files again. GitHub Actions and Pages succeeded at 27e68ba. Browser checks at 1440 and 390 pixels covered all five recorded graph histories and trace exports and all four report downloads. The final non-root Docker image passed a fresh private web smoke test with authenticated history, unauthenticated rejection and IBM snapshot loading.
- The Agents SDK ran actual inference through a loopback llama.cpp server. A final weekly review completed 15 tasks, 11 SDK financial tool calls, 23 model responses, 5,982 input tokens, 845 output tokens and 165 events. The CIO chose a macroeconomic question. Fundamentals invoked its financial tool. Challenge raised a downside scenario. The CIO requested a revision and then ordered another check. The model repeated the original scenario. Risk, audit and compliance vetoed. The reporter sealed the draft. The CLI verified all handoffs, receipts and tool values with zero outstanding requests. API spend was zero. Inference and scheduling are stopped.
- In total, four local-model drafts passed trace reconciliation. None passed the investment review gates. The first failed SDK attempt remains in the private history. No hosted model calls, trade execution or outbound recommendations occurred. All raw traces and drafts remain in ignored local storage. Cloning Git starts with an empty history.
- 56 companies remain on Pages. Of 29 additional private candidates, 23 normalized successfully. No index completeness claim. A separate private reader has 224 personal-use article links and 21 daily series. Articles do not enter the language model. The news agent uses current SEC reports.

## Resume safely

Run `uv sync --locked`, `uv run --offline pytest -q`, `uv run --offline ruff check .` and `uv run --offline aegis-ops history`. Use a trusted local model and fresh authorized captures for new work. Inspect the distinction between a stress assumption and an observed event before evaluating model quality. A small shared model repeated unsupported statements across roles. Independent reviewer prompts alone did not prevent this. Prioritize independently sourced counterevidence, reviewed issuer mappings and longer walk-forward samples. Hosted inference and continuous deployment of the private service require separate configuration and evaluation.

## Historical implementation log

The following entries describe earlier milestones and their limitations at the time.

Empty workspace initialized. No authorized datasets supplied.
M0 initial CLI doctor and strict validation passed (1 test). CI defined, remote execution unverified.
M1 offline warehouse and provider parsing passed (4 tests). No SEC user agent, approved market feed or membership history. Pilot deferred.
M2 seven tests passed including TTM, DCF, risk and infeasibility. Simplified cash flow proxy only.
M3 eight tests passed. Deterministic review chain, zero model spend, no approval capability.
M4 offline slice verified. uv sync --locked, uv run --offline pytest -q (13 passed), uv run ruff check ., uv run aegis init-db and two uv run aegis demo --offline executions passed. DuckDB session timezone explicitly set to UTC after integration regression. Quarterly Word preview inspected. Excel desktop and remote CI unverified.
Current run outputs/draft/2025/Q1/0b45774c86f7d787, snapshot ef216f5c1eea2f5caadb4688a42a14e0aa2ce56fa29a1bfd6b5ad70c6b473f69. Five synthetic issuers, 40 fiscal rows, 1630 prices, one macro observation. No provider or model fees. Draft only. Portfolio veto. No external access or approval workflow.
Next command in cloud shell: UV_CACHE_DIR=/tmp/aci-cache uv run --offline pytest -q
Next development work is provider rights validation, robust identity intervals and verified submissions-to-companyfacts joins before pilot. No entitlement inferred.
OpenOffice 4.1.17 local headless conversion. Three ODS and six ODT drafts reopened. Sample data ranges checked across conversion. 30 independent numeric checks passed, .venv/bin/pytest -q passed 13, .venv/bin/ruff check . passed. Binance BTCUSDT spot metadata only, no ingestion. Next command .venv/bin/pytest -q.

Public data milestone. SEC Company Facts, submissions, listing verification and Treasury XML fetched for a separate ten-company snapshot. Offline tests passed (16). Public data only. XOM CIK mismatch excluded, JNJ FY ending 2023-12-31 flagged for sales reconciliation. See public methodology for exceptions.
Full online CLI run matched all 23 source hashes. Snapshot 2026-12-13, 10 issuers, 60 fiscal years, 200 quarters and 486 Treasury observations. 17 local tests passed, Ruff passed. Chromium 1440 and 390 px checked navigation, filtering, company selection, CSV download, and yield history. Next command from Python directory: uv run --offline pytest -q

2026-12-13 expansion. Added 46 SEC issuers for 56 total, 336 annual and 1,120 quarterly periods, 22 industry labels. Held back DUK, NEE, PLD and SO due to lagging facts. Rebuilt from the captured SEC and Treasury payloads and verified identical JSON. Original ten issuers unchanged. 19 local tests and Ruff passed. Headless Chromium verified 334 chart variants and 112 company tables, desktop and mobile industry search, filters, navigation and CSV. Pages source confirmed as main /docs. Next command from Python directory is uv run --offline pytest -q.

2026-12-13 company and price research. Rebuilt from data/public/expanded-manifest.json without changing historical financial records. Added 56 business profiles, 448 recent 8-K and 8-K/A links and 53 complete trailing revenue comparisons. TSLA and AMD have missing Q4 amounts because amendments block derivation. HON has an amended quarter. Some cash flow measures are unavailable. 54 issuer sites returned HTTP 200 including two company investor sites. Chevron and PepsiCo blocked automated checks.

Verified uv sync --locked --offline, uv run --offline pytest -q (31 passed, 43 dependency deprecation warnings), uv run --offline ruff check ., uv run --offline aegis-research --offline and uv run --offline aegis-research --demo-ibm. The last command makes a single explicit web request even though uv package resolution is offline. IBM had 100 consecutive daily closes. No key was configured for the remaining companies. Private outputs remain ignored. Browser checks covered the ticker links and report lists for 56 issuers, desktop and mobile filtering and navigation, 334 chart variants, 112 statement tables and private download equality. The pinned TradingView loader and symbol routing were validated with retrieved assets. Live chart quotes could not be confirmed due to browser certificate and WebSocket failures.

Next run uv run --offline pytest -q from the Python directory. Follow RESEARCH.md for authorized price history. Review Actions and Pages deployment results in GitHub. Check the TradingView chart in a network with vendor connectivity and re-evaluate holdout errors before proceeding to valuation research.

A0 audit 2026-12-14. Baseline main 7b325fd. pipeline.py calls agents.review with deterministic synthetic fixtures and writes verified Excel and Word artifacts. No SDK, live queue or control plane was present. Keep this path unchanged. Locked offline suite passed 36 tests and Ruff. The private 2026-12-13 capture contains 20 authorized daily series plus the IBM example, 100 sessions each. All three forecasts ran for each. The personal RSS reader retrieved four results per selected company. Browser routing and layouts checked for both widgets using pinned assets. Direct live widget delivery hit browser certificate errors. Cover counts available for 50 issuers.

A1 local store implemented. 38 tests passed including concurrent claim, expired lease fencing, retry exhaustion, receipt accounting, restart and review hash binding. uv run --offline ruff check . passed.

A2. SDK 0.27.0 and the local Qwen2.5 1.5B Instruct Q4_K_M model completed one actual IBM committee draft with an explicit challenge, CIO revision, risk, audit and compliance vetoes. The first attempt failed from a tool context mismatch. The corrected run persisted 20 model requests with 4,129 input and 607 output tokens, zero API spend. Reviewers repeated similar language, so their opinions must not be read as independent verification. No hosted OpenAI model was called. Separate offline tests passed 41 cases. Trace and private draft remain outside Git.

Scheduling milestone. 43 offline tests passed and Ruff passed. Verified accession deduplication, first-poll baseline, calendar triggers, numeric-claim detection and mock veto enforcement. The second local model run conflated a trailing net margin change with quarterly cash flow. Preserve that raw response in the execution record. Block numeric claims in model text at review and keep measured facts in Python.

A3. 44 offline tests passed and Ruff passed. Exercised FastAPI auth, read-only access, unknown IDs and evidence tampering. Chromium at 1440 and 390 pixels verified interactive nodes, all tabs and downloaded traces for four persisted run records, including the original failed attempt. Built the root Dockerfile with a trusted CA secret and smoke-tested the read-only Compose web container with a fresh volume, UID 10001, authenticated assets and history, HTTP 401 without a password, and IBM snapshot loading. No cloud services provisioned. See OPERATIONS.md.

Coverage milestone, 2026-12-14. SEC listing, submissions and Company Facts captured for 29 additional tickers. Rebuilt 23 private histories with trailing data, 22 with trailing revenue comparisons. Verified packet creation across 79 symbols including the 56 existing issuers. AVGO and MA had insufficient qualifying periods, PANW missing or conflicting facts, INTU a capex sign exception, BKNG a balance mismatch and ROST a stale or missing latest period. They remain excluded. No complete licensed S&P 500 or Dow membership roster was assumed. Offline tests passed 47 cases and Ruff passed. The roster feature changes no public filings.

CIO assessment milestone. Added a bounded follow-up decision after the revision, passed revised work to the independent controls and tested the extra evidence route with a scripted model. 47 offline tests passed and Ruff passed. Prior live traces retain their original workflow versions.

Execution verification. 48 offline tests passed and Ruff passed, including a synthetic SDK response test for both human review and trace tampering. Separately reconciled the original IBM weekly, CVX weekly and IBM quarterly real-model drafts with the CLI verifier. The quarterly run retried after a model output error with one unsettled zero-dollar local reservation. The verifier distinguishes a complete lineage from a publishable conclusion.

Private report renderer. 48 offline tests and Ruff passed. Desktop and mobile Chromium downloaded the verified reports for three completed local-model drafts and the raw traces, including the failed run, from the private service. The text file renders the original SHA-256, sources, calculations and review flags, with numerical model commentary withheld. No report is published.

Separated dispatch and worker credentials. 49 offline tests passed, including a missing-key check that prevents the SDK from running with dispatch-only settings. Compose profile configuration validation and Ruff passed.

## Bond data · December 15, 2026

Reproduced 1,083 fixed-rate USD bonds across 55 selected issuers from Vanguard Total Bond Market Index Fund's September 30 N-PORT. Verified Linde Inc. and Schlumberger Investment SA as subsidiary issuers in separate SEC filings. Tesla's quarterly Note 8 reports two groups of non-recourse asset-backed notes. Original financial and Treasury snapshot unchanged. 52 offline tests passed and Ruff passed.

Browser verification. Chromium checked all 56 companies in quarterly and annual views at widths of 1440, 390 and 320 pixels. Visible bond terms matched the separate snapshot. All four Treasury comparisons passed bar count, date-specific yield labels, keyboard tooltip and layout checks. With the bond request blocked the dashboard still showed financial KPIs and Treasury bars. Separate checks covered the Netflix download, Oracle detail list, navigation, filters and financial CSV export. Ruff, node --check and 52 offline tests passed. The 141 dependency warnings remain.
