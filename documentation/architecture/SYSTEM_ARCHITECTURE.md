# Source and runtime architecture

The [synthetic lab](../DEMO.md) runs in its own loopback process. It reuses the warehouse and screen in an isolated temporary catalog. Browser storage holds optional scenario inputs. The static site and private console have independent lifecycles.

The [review warehouse](../data/FINANCIAL_WAREHOUSE.md) normalizes the approved JSON in a separate DuckDB. The operational ledger and synthetic catalog stay independent. The new statement adapter is opt-in.

One checkout owns the package and site. [Paths](../../src/aegis/paths.py) resolves the root from the installed editable source, independent of the shell. The two release wrappers served identical code and complicated relative paths. Build kits from the reviewed source instead. Keep the site beside the project so offline evidence and public views read the same bytes.

| Responsibility | Start reading |
| --- | --- |
| Process selection and network policy | [PowerShell](../../aegis.ps1), [bootstrap](../../offline.py), [offline dispatch](../../src/aegis/offline.py), [socket guard](../../src/aegis/network.py) |
| Public and private inputs | [SEC and Treasury](../../src/aegis/public_sources.py), [reconciliation](../../src/aegis/public_data.py), [permitted private prices](../../src/aegis/finnhub.py) |
| Deterministic demo | [Pipeline](../../src/aegis/pipeline.py), [warehouse](../../src/aegis/warehouse.py), [reporting](../../src/aegis/report.py) |
| Issuer analytics | [Valuation](../../src/aegis/valuation.py), [research](../../src/aegis/research.py), [template](../../src/aegis/research.html) |
| Private operations | [Store](../../src/aegis/ops/store.py), [workflow](../../src/aegis/ops/engine.py), [HTTP guards](../../src/aegis/ops/web.py), [library](../../src/aegis/ops/library.py) |

The web service serves authenticated read-only views and an unauthenticated health probe. The static website needs no Python backend when hosted. SQLite owns operational transactions and audit events. DuckDB and Parquet handle analytical workloads. Separate writer locks and retained source manifests support recovery. Stopping the foreground process ends the local service. No collection or inference service is required for startup.

## Configuration

`AEGIS_HOME` selects the private root. The launcher derives `AEGIS_STATE` as its data directory. `AEGIS_PORT` selects a private loopback port from 1024 to 65535. The terminal prompt supplies `AEGIS_OPS_TOKEN` if absent. `AEGIS_NETWORK` defaults offline and the launcher forces it offline. Only the [authorized refresh](../data/DATA_MANAGEMENT.md) needs an exception. Never commit values. The [template](../../.env.example) lists defaults and is not automatically loaded by PowerShell. Compose has a separate environment and storage model.

For normal operations use the launcher. The installed `aegis`, `aegis-research` and `aegis-ops` entry points retain their lower-level behavior. Review [storage differences](../data/DATA_MANAGEMENT.md) before using them. The network guard applies within Python and cannot control external browsers, native subprocesses or arbitrary third-party software.
