# Reliability audit and technical debt register

Historical baseline `48cdb16` on `feat/private-command-center`. Assessed the tracked checkout before edits. Three changes on `fix/reliability-audit` preserve existing commands, API routes, financial formulas and public assets. No critical issue or public disclosure was confirmed. High priority denotes potential private data exposure.

## Five highest-value improvements

The first three are complete locally. The last two require separate approval. Paths under `src/aegis/` are abbreviated.

| Rank and finding | Severity | Affected files | Recommended resolution | Difficulty | Status |
| --- | --- | --- | --- | --- | --- |
| 1. Direct database and legacy coverage paths relied on an indirect CLI check to avoid Pages | High | `ops/store.py`, `ops/cli.py`, `ops/coverage.py`, `ops/onboarding.py` | Enforce private destinations before opening files. Reject linked SQLite files and sidecars. | Low | Fixed. Three of three state entry points reject public roots, up from one. CLI reads the issuer list once. |
| 2. Snapshot builder forwarded local manifest annotations to the public source record | High | `public_data.py` | Validate all endpoint identities, timestamps and digests before reading captures. Export only URL, SHA-256 and retrieval time. | Low | Fixed. All 115 existing references round-trip unchanged. Extra fields are dropped. |
| 3. Treasury ingestion used a less restrictive XML parser and exposed inconsistent parse errors | Medium | `public_data.py` | Use existing `defusedxml`, forbid DTDs and reject missing dates and malformed XML consistently. | Low | Fixed. Treasury S314 findings fell from one to zero. |
| 4. Committee routing and replay span large functions with overlapping review logic | Medium | `ops/engine.py`, `ops/verification.py`, `ops/console.py`, `ops/web.py`, `ops/report.py` | Add version-specific replay fixtures before splitting stages. Align repeated unsettled-usage reporting while preserving independent verification and vetoes. | High | Open. No gate changes. |
| 5. Thin CLI and provider failure coverage leaves unattended jobs fragile | Medium | `cli.py`, `ops/cli.py`, `ops/schedule.py`, `public_sources.py` | Test transport failures and malformed SEC arrays. Reject redirects before following them. Define per-issuer recovery with explicit failures and unchanged checkpoints. | Medium | Open. Scheduling and network behavior unchanged. |

## Additional debt

| Finding | Severity | Affected files | Recommended resolution | Difficulty | Status |
| --- | --- | --- | --- | --- | --- |
| Deferred imports link ten modules, including analytics and queue storage | Medium | `valuation.py`, `ops/{store,verification,engine,model,claims,evidence,coverage,onboarding,roster}.py` | Move canonical JSON hashing to an existing shared contract when changing provenance. Preserve old hashes and keep approval replay independent. | Medium | Open. No eager import cycle across 35 Python modules and 80 direct module-level edges. Including deferred imports gives 106 edges and one cyclic component. |
| SEC extraction and period assembly combine many rules | Medium | `public_data.py` | Add golden cases for fiscal transitions and amendments before separating branches. | High | Open |
| Preview mode depends on authenticated upstream access | High if misconfigured | `ops/web.py`, `SECURITY.md`, `compose.yaml` | Keep the owner-only exception disabled on shared services. Require an ingress review before changing deployment. | Medium | Conditional. Compose omits the flag. No live ingress assessed. |
| Deprecations and dependency ownership | Medium | `forecast.py`, `ops/model.py`, `pyproject.toml`, `uv.lock` | Test a targeted statsmodels compatibility update against the forecast fixtures. Declare the directly imported OpenAI client explicitly at the next lock review. | Medium | Open. 162 warnings before and after. |
| Repeated configuration and stale polling description | Low | `compose.yaml`, `ARCHITECTURE.md`, `ops/ui/app.js`, `OPERATIONS.md` | Check shared worker and scheduler settings for drift without sharing worker credentials. Align the documented five seconds with the actual 15 seconds. | Low | Open. Seven environment names repeated. Two state-root lookups reduced to one under fix 1. |

## Size and complexity

Counts use tracked Python, JavaScript, CSS, HTML templates and shell scripts across the application, public UI, utilities and tests. Excluded generated JSON, reports, dependencies, virtual environments, lockfiles, documentation, configuration and image assets. SLOC counts nonblank lines excluding comment-only lines and Python docstrings. Physical lengths include spacing and comments.

| Language | Files | SLOC before | SLOC after | Physical lines after |
| --- | ---: | ---: | ---: | ---: |
| Python | 56 | 9,918 | 10,042 | 11,196 |
| JavaScript | 3 | 1,994 | 1,994 | 2,018 |
| CSS | 2 | 1,956 | 1,956 | 1,960 |
| HTML | 4 | 310 | 310 | 310 |
| Shell | 1 | 11 | 11 | 12 |
| **Total** | **66** | **14,189** | **14,313** | **15,496** |

Of 66 source files, 44 are application or UI files, four are utilities and 18 are tests. Tests account for 79 of 124 added SLOC. Physical lines rose from 15,348. The largest files are `ops/ui/style.css` (1,104), `ops/ui/app.js` (1,086), `/docs/app.js` (884), `/docs/style.css` (856) and `valuation.py` (843).

Python functions by physical span were led by `ops.engine.perform` (319), `ops.verification.verify` (252), `report.workbook` (208) and `valuation.discounted` (176). Ruff C901 above 10 flagged **23 functions before and after**. Top scores were `perform` 51, `web.application` 31 including nested routes, `public_data.periods` 30, `public_data.extract` 27 and `onboarding.refresh_sec` 26.

Node's Acorn parser found 314 JavaScript functions including callbacks. Private `directory` was longest at 105 lines. Starting at one and counting conditionals, loops, nondefault cases and catches outside nested functions, three scored above 10. Private `committee` and public `draw` scored 14 each. Private `draw` scored 13.

No exact repeated eight-line windows of at least 120 characters appeared in trimmed, significant Python or JavaScript lines outside tests. Manual review found three unsettled-usage checks and overlapping fiscal checks in `company.py` and `valuation.py`. Preserve independent reconciliation.

## Security and verification

- `uv audit --frozen` reported zero known vulnerabilities or adverse statuses. `uv --offline pip check` passed for 71 packages. Of 17 direct runtime dependencies, 16 have explicit imports and PyArrow supports Pandas Parquet operations. None confirmed unused. The OpenAI client arrives transitively. Lockfile unchanged.
- Optional Ruff security alerts on `src` fell from 10 to nine. Six S608 queries use internal table and field choices. Three S310 URL sites use public feeds. See rank 5. The separate scripts scan reported 24 S101 browser assertions. Use normal Python without optimization. Default Ruff passed.
- A value-suppressed scan of 93 tracked files checked provider tokens, key headers, URL credentials, assignments and filenames. Two test placeholders, no confirmed real credential. No private runtime markers in nine Pages files. Finnhub uses a header. Keep Alpha Vantage query URLs out of logs. Git history, host secrets and live infrastructure were outside scope. File guards assume trusted local permissions.
- **107 offline tests passed**, up from 102 previously recorded. Statsmodels 0.14.6 produced 22 Pandas and 140 NumPy deprecations. Added path, metadata and XML cases in `tests/test_operations.py` and `tests/test_public.py`.
- Python 3.12 `sys.monitoring.LINE` during pytest against positive executable lines from stdlib `trace` measured **5,569 / 6,343 (87.8%)** under `src/aegis`. Operations reached 89.4%, `ops/web.py` 92.6%, `public_data.py` 69.7%, `cli.py` 20.7% and `ops/cli.py` 26.7%. No prior percentage, branch, subprocess or JavaScript coverage measured.
- Headless Chromium verified 56 issuers, four Treasury comparisons and missing-bonds fallback at 1440, 390 and 320 pixels using `scripts/check_bond_views.py`. Authenticated offline records exercised all eight private views, empty history and both downloads at 1440 and 390 pixels. A browser-native assertion preserved CSP. No deployment, model calls or persistent workers.

Recheck from the Python directory with `uv run --offline pytest -q`, `uv run --offline ruff check .` and `uv run --offline ruff check --select C901,S src scripts`. The last command reports the open diagnostics. Advisory queries require network access. Larger changes in open rows need a separately authorized sprint.

## Offline release follow-up

The former preview bypass has been removed. The SEC and Treasury client rejects redirects before following them. The operations status and recovery paths now have offline tests. The complex committee functions, dependency warnings, cross-platform validation and external entitlement review remain open.
