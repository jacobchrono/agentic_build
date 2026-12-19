# Offline verification

For the [lab](../DEMO.md), include `tests/test_lab.py` and the package checks in `tests/test_layout.py`. Run the five-minute tour in a browser separately.

For the historical model run `uv run --offline --locked pytest -q tests/test_performance.py tests/test_financial.py`. The pinned pilot checks fiscal boundaries, individual inputs, missing values, model holds, report escaping and restored output under a different database time zone. A new extract needs an independently verified regression baseline. Retain the original vintage.

For warehouse changes run `uv run --offline --locked pytest -q tests/test_financial.py` before the full suite. Keep package files unchanged during tests because the demo hashes their bytes. Follow the [schema contract](../data/FINANCIAL_WAREHOUSE.md). Next priorities are verified vintage archives, issuer histories and reconciliation coverage.

From the development checkout after [locked setup](../getting-started/INSTALLATION.md), use a fresh shell without provider credentials, custom state or unrelated pytest plugins. Tests use temporary local stores, loopback HTTP and mocked providers. Do not run optional provider refresh, model servers or scheduler commands as regression tests.

```powershell
$env:AEGIS_NETWORK = 'offline'
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
uv pip check
uv run --offline --locked python -m compileall -q src tests scripts offline.py
uv run --offline --locked ruff check .
uv run --offline --locked python scripts/check_docs.py
uv run --offline --locked python scripts/check_site.py
uv run --offline --locked pytest -q
```

Stop on a nonzero exit. `.\aegis.ps1 test` runs pytest through the offline bootstrap. For a targeted check append a path to the uv pytest command, such as `tests/test_math.py`. Compilation writes disposable bytecode. Ruff and pytest may create ignored caches. No credentials, data download or inference required. Check [website JavaScript](../website/WEBSITE_MAINTENANCE.md) separately.

| Scope | Evidence to require |
| --- | --- |
| Financial preservation | Math, public facts, issuer, valuation, forecast and research fixtures, vintage-conditional PFE check and unchanged public hashes |
| Operations | Committee, evidence vetoes, ledger, limits, web authorization and cold restore tests |
| Distribution | Layout, package data, offline guard, launcher, preview, boundary tests and fresh kit rehearsal |

The [workflow](../../.github/workflows/test.yml) provisions dependencies online before offline checks. Its permissions are read-only. Remote CI execution remains unverified. A collection error means an entire module may be untested. Record exact interpreter, missing modules, failures, skips and elapsed time. Never remove failing checks.

## Checking a wheel-installed development environment

For an existing verified development environment, check the lock with `uv lock --offline --check` and dependencies with `uv pip check --offline`. Preview any proposed replacements with `uv sync --offline --locked --check`. A local wheel and its registry equivalent may have different origins. Verify the selected wheel hashes and installed versions against the lock before proceeding. Stop for missing packages or version changes.

If only package origins differ, preserve the installation. Set the offline variables above and insert `--no-sync` after `--locked` in each verification command, for example `uv run --offline --locked --no-sync pytest -q`. This checks the installed environment. Use [offline setup](../getting-started/OFFLINE_SETUP.md) for a new machine.

## Current limitations and roadmap

Windows CPython 3.12.14 with uv 0.9.26 passed the locked dependency, compile, Ruff, site and link checks on December 18, 2026. At d8a4509, pytest reported 176 passes, three NTFS fixture permission failures, three Windows symlink skips and 162 dependency warnings in the sandbox. All three NTFS cases passed in native Windows temporary storage. Windows error 1314 skips only creation of a symbolic link. On an approved host with symlink privileges, require these cases to run too. An access-denied error for NTFS links in a restricted sandbox is a separate environment failure. Use native Windows temporary storage. Do not relax permissions on private data.

Review statsmodels compatibility with NumPy and pandas before the next dependency refresh. Linux kit installation, Docker builds, visual Office inspection, live providers, inference and a replacement computer remain outside this Windows check.
