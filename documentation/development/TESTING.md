# Offline verification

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

## Current limitations and roadmap

Local diagnostic tests ran outside the complete locked stack. DuckDB, exchange calendars, the Agents SDK and Windows symlink privileges limited coverage. No clean installation, image build, Office rendering, live feed, hosted model, local inference or full populated warehouse recovery has been certified. Next verify locked Windows and Linux environments, rehearse recovery with representative authorized state, then review stale inputs and provider permissions. Expand automation only after these checks.
