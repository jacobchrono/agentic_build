# Operator and developer guide

[Run the synthetic lab](DEMO.md) · [Verify development environments and return changes](development/DEVELOPMENT_ENVIRONMENT.md)

Before editing, read the [development rules](../AGENTS.md) and verify the [main checkout](development/GIT_WORKFLOW.md).

For an offline MSFT, AAPL and PFE comparison, see [historical performance](financial-models/FINANCIAL_METHODOLOGY.md). It includes the private HTML export, fiscal alignment rules and exception review.

Start a statement review with the [financial warehouse guide](data/FINANCIAL_WAREHOUSE.md). It covers offline inspection, schema, lineage, quality rules and isolated copies.

New here? Read installation, the operating manual and the data map in order. Rehearse recovery before adding irreplaceable inputs. Review [Windows test results and symlink requirements](development/TESTING.md) before relying on a new installation. Commands assume a PowerShell terminal at the project root unless a step changes location.

## Subject ownership

Jacob Clement maintains this documentation. Each row points to the procedure to update when behavior changes.

| Goal | Authoritative guide |
| --- | --- |
| Install on Windows or choose a runtime | [Installation](getting-started/INSTALLATION.md) |
| Start or stop, browse statements, analyze a company, save a private draft | [Operating manual](operations/OPERATING_MANUAL.md) |
| Find a command quickly | [Printable reference](operations/QUICK_REFERENCE.md) |
| Run disconnected or transfer an offline kit | [Offline setup](getting-started/OFFLINE_SETUP.md) |
| Locate data, evaluate licensing or refresh a snapshot | [Data management](data/DATA_MANAGEMENT.md) |
| Understand financial outputs and forecasting | [Financial methodology](financial-models/FINANCIAL_METHODOLOGY.md) |
| Inspect history and run a supervised committee | [Agent operations](agents/AGENT_OPERATIONS.md) |
| Update and check the website | [Site maintenance](website/WEBSITE_MAINTENANCE.md) |
| Back up or replace a computer | [Backup and recovery](operations/BACKUP_AND_RECOVERY.md) |
| Diagnose an error | [Troubleshooting](operations/TROUBLESHOOTING.md) |
| Understand component responsibilities and configuration | [Architecture](architecture/SYSTEM_ARCHITECTURE.md) |
| Run tests, check limitations and see the roadmap | [Verification](development/TESTING.md) |
| Manage Git, synchronize or recover | [Git workflow](development/GIT_WORKFLOW.md) |
| Develop a feature | [Contributing](../CONTRIBUTING.md) |
| Build a release | [Release management](development/RELEASES.md) |
| Recover old plans or manuals | [Historical records](reference/HISTORICAL_DOCUMENTATION.md) |

[Project overview](../README.md) · [Security](../SECURITY.md) · [Change log](../CHANGELOG.md)

Use `.\aegis.ps1 data ratios MSFT` for [extended historical ratios](financial-models/FINANCIAL_METHODOLOGY.md#extended-historical-ratios) and review all eligibility holds.
