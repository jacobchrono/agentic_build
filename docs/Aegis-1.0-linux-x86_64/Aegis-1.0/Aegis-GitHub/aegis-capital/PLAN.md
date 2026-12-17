# Implementation plan

See [STATUS.md](STATUS.md) for the current handoff. Earlier milestones track the full master specification. The agent runtime milestones appear below.

- [ ] M0 Foundation: inspect environment, project setup, repository guidance, architecture/ADR, source registry, config, CLI, fixtures, contracts, tests and CI.
- [ ] M1 Data vertical slice: fixture universe, EDGAR/price/macro adapters, bronze/silver/gold, identity and historical membership, data quality and coverage, point-in-time query. Then permissioned diverse five-issuer pilot.
- [ ] M2 Deterministic analytics: statements, factors, DCF/comps, macro, scenarios, risk, reproducible math with golden tests. Build simple paper strategy and historical safety gates.
- [x] M3 Agent orchestration: bounded agent roles, evidence ledger, structured outputs, mock/optional LLM, CIO/red team/review, idempotent task runner and cost control.
- [ ] M4 Reporting: executive Excel workbook with native charts, screener/company views, company report and quarterly draft, chart/metric tie-out and publication gate. Ensure offline end-to-end is useful.
- [ ] M5 Full universe: authorized membership import, incremental backfill and scale profiling, report actual coverage; parallel work only within limits. Expand sector lenses and all three strategies. Add full-universe report batch generation and incremental updates.
- [ ] M6 Backtesting & validation: point-in-time historical data if authorized, walk-forward research, costs, benchmarking, holdout validation, risk scenarios, forecast scorecard. If historical membership missing, block proper universe-level historical performance claims.
- [ ] M7 Operations: scheduling, durable retries/resume, alerts, backups, recovery, budget dashboards, human approval, documentation and security review. No enablement of paid jobs or external services without approval.
- [ ] M8 Optional extensions after acceptance: Streamlit read-only research portal, PostgreSQL/server deployment, licensed data provider integration, retrieval index, more sophisticated factor models. Keep optional features from blocking core delivery.
Sequential dependencies. Track partial vertical slices in STATUS.md. Live pilot requires approved inputs.

## Verified checkpoints within the open milestones above

- [x] M0 local setup, CLI, contracts subset, locked dependencies and offline CI definition
- [x] M1 fixture warehouse, point-in-time version tests, separate local source parsers
- [x] M2 simplified DCF, factor ranks, risk and isolated next-session fills
- [x] M3 deterministic review sequence with evidence references and risk veto
- [x] M4 two workbooks, six Word drafts, artifact hash checks and negative release test

## Outstanding acceptance gates

- [ ] M0 complete strict envelopes, operational diagnostics and configuration validation
- [ ] M1 verify rights, add transport, migrations, immutable listing histories, full QC and five real issuer pilot
- [ ] M2 validate accounting mappings, sector models, comps, benchmark statistics and scenario sensitivity
- [ ] M3 complete permissioned roles, independent math audit, granular evidence and durable retry handling
- [ ] M4 audience exports, full dashboard scope, desktop QA and authenticated hash approval
- [ ] M5–M8 follow section 19 after prerequisites
- [x] M4 supplement — Apache OpenOffice Calc and Writer exports and Q1 model review. Visual desktop QA remains open.

- [x] Public data pilot, SEC filing links, Treasury history, web comparison and source notes
- [ ] Follow up with issuer succession review, point-in-time restatement history, licensed quotes and benchmark rights. Keep external research drafts gated.
- [x] Extend public dashboard to 56 selected companies with industry filtering and issuer-specific accounting checks
- [ ] Recheck DUK, NEE, PLD and SO after fresher Company Facts arrive, including utility and REIT mappings

- [x] Expand company profiles, current reports and reconciled trailing comparisons. Add opt-in price charts and direct links.
- [x] Build private operating reviews, a daily API and CSV adapter, and the initial ARIMA walk-forward experiment.
- [ ] Confirm display in a browser with working TradingView connectivity, monitor the loader pin and check Chevron and PepsiCo links manually.
- [x] Add permitted daily coverage beyond IBM and a separate private cash yield sensitivity with downside scenarios.
- [ ] Review corporate actions and evaluate longer untouched price samples before considering recommendations.

## Agent architecture milestones, December 2026

- [x] A0 audit the original pipeline and preserve the 56-issuer data dashboard, add personal feed reader, AR and MA evaluation and filing share counts.
- [x] A1 persist immutable evidence, leases, handoffs and budgets independently of the offline demo.
- [x] A2 connect CIO and specialist agents through the OpenAI Agents SDK. Add independent valuation, challenge, risk and review controls.
- [x] A3 schedule jobs and privately expose real events, graph, evidence and artifacts via FastAPI. Test recovery and Docker deployment.
- [x] A4 run live local inference, validate the complete trace and document coverage and remaining gates.
- [x] Add private SEC candidate capture and replay with accounting checks and explicit exclusions. Accept authorized constituent files.
- [ ] Verify membership vintages and ticker mappings against a permitted index roster. Reconcile six excluded issuer histories and review each additional issuer before enabling valuations.
- [x] Reconcile financial tool outputs, model receipts and delegated tasks against sealed draft hashes. Reject incomplete records at approval.

- [ ] Test an approved hosted model separately with explicit billing authorization. Benchmark independent gap detection against expert-reviewed evidence before relying on any model opinion.
- [ ] Before continuous private deployment, validate restores, access control, quotas, alerts and scheduler availability on the chosen host. No persistent worker or scheduler is enabled by default.

## Bond views · December 15, 2026

- [x] Produce and test a separate SEC bond snapshot for all 56 Overview selections.
- [x] Replace the Overview Treasury panel, simplify the Treasury tenor comparison and verify desktop and mobile rendering.

## Offline Stable 1.0

- [x] Preserve the baseline, isolate the release, default to offline and validate the Linux dependency kit, authenticated workspace and cold restore.
- [ ] Verify on Windows 11 with WSL2, native Windows with matching wheels, and a separately prepared Docker image. Evaluate an approved local model when supplied.
