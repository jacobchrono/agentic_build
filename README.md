# Aegis Capital Intelligence

Explore fictional issuers in the [synthetic modeling lab](documentation/DEMO.md). After setup run `.\aegis.ps1 lab` and open [the lab](http://127.0.0.1:8765/). Its scenarios and bond shocks are separate from the saved public data and private research. See [development environments](documentation/development/DEVELOPMENT_ENVIRONMENT.md) for the cloud automation hold and owner publication steps.

For development, use the [existing main checkout](documentation/development/GIT_WORKFLOW.md) and follow [AGENTS.md](AGENTS.md).

Use `.\aegis.ps1 data analyze` to compare [historical statements and ratios](documentation/financial-models/FINANCIAL_METHODOLOGY.md) for Microsoft, Apple and Pfizer. Check the review date before relying on a result.

From the checkout, run `.\aegis.ps1 data status` for [offline financial coverage, missing fields and lineage](documentation/data/FINANCIAL_WAREHOUSE.md).

A local investment research workbench maintained by Jacob Clement. Aegis connects reported earnings to cash flow, filing evidence and borrowing conditions. An analyst can investigate a company, identify missing assumptions and save a private research draft for human review.

**Functional prototype · Research only.** No live orders, custody or investment advice. Historical coverage is selective and does not establish index membership, current valuation or investment performance.

## Start here

From the repository root in Windows PowerShell, preview the saved website with standard Python 3.12 or 3.13 on PATH.

```powershell
.\aegis.ps1 dashboard
```

Open [the local website](http://127.0.0.1:8000/). Press Ctrl+C to stop. Widgets are disabled in preview. See [the last verified Pages deployment](documentation/website/WEBSITE_MAINTENANCE.md) before sharing an external link.

For private work, install uv and CPython 3.12 per the [installation guide](documentation/getting-started/INSTALLATION.md). Review the private storage location first. The sync step may download packages.

```powershell
uv sync --locked --python 3.12
.\aegis.ps1 inventory
.\aegis.ps1 doctor
.\aegis.ps1 start
```

Enter a private operator password at the prompt. Visit [the library](http://127.0.0.1:3000/library) as `operator`. In a second terminal at the same root with the same home, run any of these independently.

```powershell
.\aegis.ps1 health
.\aegis.ps1 value PFE
.\aegis.ps1 research
.\aegis.ps1 stop
.\aegis.ps1 test
```

The valuation records unavailable inputs. HTML drafts and results stay under `AEGIS_HOME`, normally `$HOME\.aegis-offline`. Never put a private home in a checkout or publish its contents. See the [operating manual](documentation/operations/OPERATING_MANUAL.md) and [printable reference](documentation/operations/QUICK_REFERENCE.md).

## What runs where

```mermaid
flowchart LR
  Sources[SEC and Treasury] -->|authorized capture| Cache[Private cache and manifests]
  Cache --> Validation[Python reconciliation]
  Validation -->|human release review| Snapshot[Approved JSON]
  Snapshot --> Site[Static dashboard]
  Snapshot --> Analysis[Private analysis]
  Inputs[Permitted local inputs] --> Analysis
  Analysis --> Store[DuckDB and Parquet]
  Analysis --> Drafts[Private draft reports]
  Analysis --> Committee[Bounded committee]
  Committee --> Ledger[SQLite review history]
  Ledger --> Human[Human review]
```

| Area | Evidence and scope |
| --- | --- |
| Cached data | December 13, 2026 snapshot of 56 issuers, 1,120 quarters, 336 annual observations and 486 yield dates. September 30 bond sample contains 1,083 individual bonds plus grouped disclosures. Check each observation date. |
| Locally checked | Locked Windows CPython 3.12 environment, snapshot integrity, financial fixtures, offline inventory, authenticated routes, mock committee, forecast tests, report generation and isolated recovery. |
| Demonstrations | Five synthetic companies drive Excel and Word examples. A scripted committee exercises workflow controls. Neither demonstrates autonomous performance. |
| Implemented, awaiting full validation | Licensed live inputs, real model-assisted review, Docker and Linux kit installation. External collection and inference require separate authorization. |
| Next | Review the deployed site and historical exposure. Verify symlink behavior on a privileged test host and rehearse recovery on a second computer. |

Python, pandas, NumPy, statsmodels, DuckDB, PyArrow and SQLite handle analysis and storage. FastAPI and Uvicorn serve private views. Jinja, XlsxWriter and python-docx render drafts. The static site uses HTML, CSS and JavaScript. The Agents SDK is used for bounded committee work.

## Repository guide

| Location | Purpose |
| --- | --- |
| [src/aegis](src/aegis/cli.py) and [ops](src/aegis/ops/cli.py) | Analysis, providers, reporting and private operations |
| [docs](docs/index.html) | Approved public site files only |
| [documentation](documentation/README.md) | Owner procedures and engineering references |
| [tests](tests/test_layout.py) and [scripts](scripts/check_site.py) | Offline regression and local validation |
| [pyproject.toml](pyproject.toml) and [uv.lock](uv.lock) | Project and dependency resolution |
| `docs-internal/` and `release/` | Ignored local review records and build artifacts |

Start with [offline setup](documentation/getting-started/OFFLINE_SETUP.md), [data and refresh](documentation/data/DATA_MANAGEMENT.md), [financial methodology](documentation/financial-models/FINANCIAL_METHODOLOGY.md), [agents](documentation/agents/AGENT_OPERATIONS.md), [backup](documentation/operations/BACKUP_AND_RECOVERY.md) or [testing](documentation/development/TESTING.md). Read [security](SECURITY.md) before sharing. Public-source availability does not establish redistribution rights. Git history can retain material removed from the current site.

Use `.\aegis.ps1 data ratios MSFT` for [extended historical ratios](documentation/financial-models/FINANCIAL_METHODOLOGY.md#extended-historical-ratios) and review all eligibility holds.
