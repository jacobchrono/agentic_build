# Troubleshooting

If a cutoff predates the available capture, locate a genuine earlier archive. For withheld trailing data, inspect `.\aegis.ps1 data quality PFE` with the affected symbol. Preserve a failed build and use a new private destination after [review](../data/FINANCIAL_WAREHOUSE.md).

Use the project root and a private terminal. Avoid pasting full traces, environment dumps or private paths into public issues.

| Symptom | Check and recovery |
| --- | --- |
| Launcher missing or blocked | Check `git rev-parse --show-toplevel` and `Get-Item .\aegis.ps1`. Use the direct interpreter in [installation](../getting-started/INSTALLATION.md). |
| No environment, 3.12 required, module missing | Verify the selected interpreter, then sync the original lock or prepare a fresh offline kit. An incomplete dev environment takes precedence over the kit. |
| No matching distribution or hash mismatch | Check OS, architecture, Python and trusted kit digest. Rebuild on a matching host. |
| Wrong data or conflicting state | Stop. Compare the actual home and disk with backup receipts. Check legacy folders and container volumes. Reopen a clean shell with the intended absolute home. |
| Private path, linked folder or permission error | Use an owner-only local folder outside the checkout without links. On Linux require mode 0700. Do not relax permissions or move live databases. |
| Address busy, lock timeout or connection refused | Check `Get-NetTCPConnection -LocalPort 3000` and the launching terminal. Stop the correct instance or choose a free `AEGIS_PORT` in both shells. Preview uses 8000. |
| HTTP 401 | Re-enter operator and the local password. Restart with a new private password if needed. |
| Website check failed | Review `git status --short --ignored -- docs` and compare files and hashes to [site policy](../website/WEBSITE_MAINTENANCE.md). Never approve an unexpected file. |
| Withheld forecasts, stale data or absent fair value | Inspect the draft, reconciliation flags, fiscal coverage, eligible inputs and dates. Never backfill a price by assumption. |
| Job stuck or suspended | Review `.\aegis.ps1 status`, then [history and trace](../agents/AGENT_OPERATIONS.md). Preserve evidence and resolve lease, budget or source issues first. |
| Backup refused or integrity error | Stop writers, check private file types, destination and free space. [Restore](BACKUP_AND_RECOVERY.md) a verified copy separately. Never edit the ledger by hand. |
| WinError 1314 in link tests | Windows blocked creation of a test symlink. Only symbolic-link cases skip on error 1314. Native junction and hard-link checks still run on Windows. Use an approved environment with symlink privileges for the remaining checks. |
