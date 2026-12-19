# Aegis desk reference

[Synthetic lab](../DEMO.md) · `.\aegis.ps1 lab` · [port 8765](http://127.0.0.1:8765/) · Ctrl+C

`.\aegis.ps1 data analyze` compares the pilot companies. `.\aegis.ps1 data issues` reviews the entire extract. See [historical performance](../financial-models/FINANCIAL_METHODOLOGY.md).

Use `.\aegis.ps1 data status` for health and `.\aegis.ps1 data lineage PFE fcf` for quarterly cash inputs. See [inspection commands](../data/FINANCIAL_WAREHOUSE.md).

Windows PowerShell at the project root. Use the same absolute `AEGIS_HOME` and port in both terminals. Default home is `$HOME\.aegis-offline`. Complete [installation](../getting-started/INSTALLATION.md) first.

| Goal | Command or address |
| --- | --- |
| Commands and prerequisites | `.\aegis.ps1 help` then `.\aegis.ps1 doctor` |
| Cached site | `.\aegis.ps1 dashboard` → [preview](http://127.0.0.1:8000/) |
| Private server | `.\aegis.ps1 start` → [library](http://127.0.0.1:3000/library), user `operator` |
| Console and dashboard | [Operations](http://127.0.0.1:3000/) · [market](http://127.0.0.1:3000/market/) |
| Live check and ledger | `.\aegis.ps1 health` and `.\aegis.ps1 status` |
| Stop | Ctrl+C in the matching window or `.\aegis.ps1 stop` for private server |
| Restart | Wait for stop, then `.\aegis.ps1 start` |
| Coverage | `.\aegis.ps1 inventory` |
| Saved calculation | `.\aegis.ps1 value PFE` |
| Private HTML | `.\aegis.ps1 research` |
| Synthetic Excel and Word | `.\aegis.ps1 reports` in a disposable demo home |
| Mock committee | `.\aegis.ps1 demo` in an isolated initialized home |
| History and verification | `.\aegis.ps1 ops history` then `.\aegis.ps1 ops verify $run` using the recorded ID |
| Offline tests | `.\aegis.ps1 test` |
| Cold backup | `.\aegis.ps1 backup $copy --authorized` |
| Fresh restore | `.\aegis.ps1 restore $copy $new` |

Set `$copy` and `$new` per [recovery](BACKUP_AND_RECOVERY.md). Never overwrite existing state. Check the printed paths, dates and missing inputs before using a result. [Operating manual](OPERATING_MANUAL.md) · [Troubleshooting](TROUBLESHOOTING.md)

Use `.\aegis.ps1 data ratios MSFT` for [extended historical ratios](../financial-models/FINANCIAL_METHODOLOGY.md#extended-historical-ratios) and review all eligibility holds.
