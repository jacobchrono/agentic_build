# Aegis 1.0 Offline Stable · Release assessment

**Decision on 2026-12-17** · Suitable for private, historical research on the tested Linux target with the documented prerequisites. No live data, investing authority, hosted performance or production deployment is implied. [Installation and recovery instructions](OFFLINE.md) are part of the kit.

## Preservation and scope

The clean original branch `feat/private-operations-readiness` at `fd8dc3cf27ccfda44215344c03e1c434f17d10ea` was preserved before development. Its working tree had no pending tracked edits or untracked non-ignored files. The checkout was nine commits ahead of the recorded main branch. Four commits had no locally recorded remote branch containing them, namely `5608d53`, `48cdb16`, `32cab73` and `fd8dc3c`. No live remote comparison was made.

A baseline Git bundle restored into an independent checkout matched the baseline source ZIP. The release branch `release/offline-v1` contains the local integration and retains the historical refs in the bundle. Only tracked source and public snapshots belong in the source ZIP. The Linux kit adds locked dependencies. Both kits exclude private state, model weights and credentials. The Git bundle contains development history and must remain private.

## Acceptance evidence

| Area | Classification | Evidence and boundary |
| --- | --- | --- |
| Python application and dependency installation | Implemented and verified offline | Fresh CPython 3.12.14 environment on x86-64 Debian 13. 70 cached, RECORD-checked wheels. No broken pip requirements. Initial dual-Python tag selection corrected before the successful install. |
| Authentication, dashboard and archive | Implemented and verified offline | Browser drill at 1440 and 390 pixels before and after cold restore. Anonymous research requests returned 401. The library, AAPL calculation, IBM bonds, statement table, Treasury charts, generated 56-issuer draft and operations views opened. The widgets were disabled. |
| External access controls | Implemented and verified at the application boundary | No external page requests, WebSockets or page errors observed in the drills. Server reported zero denied application socket attempts during normal browser use. DNS, TCP and UDP negative controls were denied in tests. Linux connect tracing reported no internet-family connections during installation and the regression run. |
| Physical network disconnection | Incomplete | This host denied both unprivileged user mapping and a separate network namespace. Browser interception, DNS restrictions, Python audit guards and connection tracing do not certify operating-system isolation. Repeat on a physically disconnected target for a host-level claim. |
| Valuation, forecasts, private drafts | Implemented and verified offline | AAPL statement valuation, deterministic SIM DCF, chronological price experiment with six holdouts per model, HTML draft, Excel and Word demo files. No claims of predictive superiority. |
| Committee and human controls | Implemented and verified with mocks | The bounded demo finished 15 stages and 74 events with a Risk veto. Tests cover blind challenge, counterevidence, disagreements, unsupported claims, accountable revisions, retry limits and hash-bound human approval. No external release or trade tool. |
| Backup and recovery | Implemented and verified offline | One mock ledger and 24 additional files restored to a new root. Trace equality, warehouse reopening, output hashes and all pauses checked. Separate approved-fixture recovery exercised review and evidence retention. Tampered content and linked files were rejected. |
| Windows 11, WSL2 and Docker | Implemented but unverified on target | Launch instructions, Windows wrapper and two validated Compose configurations supplied. No Windows host or cached Docker image. Native Windows needs matching wheels. |
| Actual local model | Requires additional local assets · experimental | No authorized GGUF or llama-server executable found in the release environment. No inference attempted. Earlier local drafts passed trace reconciliation and failed investment review. Mock success cannot establish reasoning quality. |
| New market data, news and index coverage | Requires authorized network access or permitted local files | Current data and complete index membership are unavailable. Automatic Google News RSS search is disabled. No credentials or downloads required for snapshot operation. |

### Regression results

The single complete `sh ./aegis verify` run in the local-wheel install recorded 142 passes, one failure and 162 dependency warnings. The Alpha Vantage denial exposed a generic permission error where callers expect PriceError. Restored the adapter contract and isolated the mock transport so its credential-redaction assertion remains exercised. The subsequent targeted run passed all 39 tests in test_forecast, test_research, test_offline, test_operations and test_valuation. All 143 tests have passing evidence across runs. There was no second full run. Dependency warnings from statsmodels integration with Pandas and NumPy remain. Ruff, lock validation, Compose configuration and both JavaScript syntax checks passed.

Run `sh ./aegis verify` for the suite. Optional browser verification uses externally provisioned Playwright and Chromium. Run `scripts/check_offline.py` from the Python project on a disposable home with exactly one mock draft, with `AEGIS_HOME` set to its absolute path. The script starts and stops its own temporary server. Never use it on production history.

## Financial coverage

`Coverage.json` alongside the release provides the per-issuer inventory. Run `sh ./aegis inventory` for a new dated report. The December 13, 2026 snapshot contains 56 selected companies, 336 annual records, 1,120 quarters and 486 Treasury curves through December 11. The September 30 bond sample is separate. All issuers passed the existing reconciliation checks. Seven lack latest free cash flow, six lack cover shares, six have quarterly spacing flags and three lack TTM and trailing growth. Categories overlap. No active licensed market series, benchmark, roster registry or quarantine files were found in the supplied private data. This does not certify full index coverage.

Five ignored valuation artifacts were found in the source checkout. All five were preserved outside release archives, restored into a new private root, checked against their digests and opened in the library. Three legacy artifacts use the recorded assumptions cutoff. Older private agent histories, licensed captures and personal-reader records mentioned in the handoff were not available in this checkout. They cannot be recovered from Git. Synthetic fixtures remain separate from historical statements.

## Compliance register

The [authoritative source register](Aegis-GitHub/aegis-capital/src/aegis/source_policy.csv) feeds the existing provider registry. It distinguishes document retrieval, APIs, widgets, user navigation and dependency preparation. The policy observations are from the December 17 review. No live financial retrieval or policy polling occurred during release development.

- **Blocked** · Google News `/rss/search` is outside the general allow rules. Automated retrieval remains disabled even in a connected checkout. The parser can handle authorized saved records only.
- **Conditional** · SEC descriptions and contact, fixed endpoint shapes, one serialized collection stream, throttling and denial handling must be preserved. Treasury and SEC client checks handle user-agent groups, path specificity, wildcard and end anchors, encoding and allow ties. The bounded policy cache is in memory per origin. Success expires after 24 hours. For a missing policy (404 or 410), only a separately authorized registered official API may proceed for up to one hour before rechecking. Website document requests fail closed. Redirects, access denial, rate limiting, unavailable or malformed policies are rejected. These controls were exercised with fixtures.
- **Unresolved** · A permissive or absent robots file does not grant commercial use, retention, model input or redistribution rights. Confirm current terms, subscription, provider limits, licensing, local model rights and transfer permissions before enabling connected operation or sharing any files. Third-party widgets are excluded from the local dashboard. No universal compliance certification is made.

No service was left running. The public Pages tree remains unchanged. No push, external deployment, hosted inference, subscription, continuous worker, scheduler or trading was activated.
