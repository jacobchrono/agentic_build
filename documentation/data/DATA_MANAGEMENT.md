# Data map and authorized refresh

Before refresh, [inspect the cached warehouse](FINANCIAL_WAREHOUSE.md) for coverage, exceptions and the incremental dry-run. The connected procedure below remains a full capture.

The approved statement snapshot and bond sample live in [the website](../website/WEBSITE_MAINTENANCE.md). The launcher defaults to `$HOME\.aegis-offline`. All locations below are relative to that private home unless marked checkout. Treat every private file as sensitive and back up originals before changes.

| Location | Authority and handling |
| --- | --- |
| Checkout `docs/snapshot.json` | Reviewed public extract. Issuer symbol and zero-padded SEC CIK identify the company. `annual` and `quarterly` contain end date, accession `id`, form and filing dates. `ttm` is a derived four-quarter summary. `rates` are dated Treasury observations by `tenors`. Preserve each vintage. |
| Checkout `docs/bonds.json` | Dated issuer bond rows and grouped disclosures, separate sources and observation date. No verified collection timestamp. |
| `data/public` | SEC and Treasury compressed inputs keyed by hash, capture manifests and derived Parquet. Bond sources in `bonds`. Archive captures for replay. Never assume continued availability. |
| `inputs` and `data/expanded` | Operator assumptions, permitted prices, rosters, private captures, registries and quarantine evidence. Preserve point-in-time membership and rights. |
| `data/catalog.duckdb` | Analytical tables and permitted Finnhub observations. Preserve database and source evidence. No automated price feed is required. |
| `data/bronze`, `silver`, `gold` and `quarantine` under data | Raw, normalized, modeled and rejected records. Rebuild derived tables only with the same inputs, versions and permissions. |
| `data/operations.sqlite` and `data/reader.html` | Durable tasks, events, leases, evidence, controls, usage and approval history, plus optional generated reader. No Git recovery. |
| `data/tasks.sqlite` and `outputs/draft` | Synthetic workflow history, reports and manifests. Reproducible examples can still identify a particular reviewed run. |
| `data/valuations` and `data/reports` | Content-addressed calculation JSON and dated private HTML. Preserve reviewed artifacts, original inputs and run settings. |
| `models`, external `AEGIS_GGUF` | Operator-provided binaries. Preserve license, version and checksums separately. |
| Temporary locks, journals and stop requests | Runtime coordination. Stop writers before backup. Never manually clear active state. Terminal logs and any redirected output require private handling. |

The low-level CLI uses working-directory paths, `aegis-research` writes to checkout `outputs/research` and bare `aegis-ops` defaults to relative `data` unless `AEGIS_STATE` is set. These legacy paths are outside the standard home backup. Use the launcher for daily work. Docker state is separate.

## Sources and rights

Review the [source policy](../../src/aegis/source_policy.csv), access terms, retention and redistribution permissions before acquisition or sharing. SEC filings and Treasury yield curves are historical. Source hashes do not guarantee accuracy. Finnhub and Alpha Vantage require separate permissions and can have quotas and fees. Locally supplied market and constituent data remain private. Never infer index history from today's roster. Google News RSS collection is disabled. External widgets are display-only. Never scrape them or republish proprietary records, agent output or forecasts.

## Refresh statement and rate evidence

Use the development checkout root, stop writers, back up, and verify the existing home. This procedure deliberately runs the low-level executable from the private home to keep caches out of Git. It creates a new candidate, never edits the site. Set `$privateRoot` as in the [manual](../operations/OPERATING_MANUAL.md).

```powershell
$cli = (Resolve-Path .\.venv\Scripts\aegis.exe).Path
$candidate = Join-Path $privateRoot ("outputs\public\snapshot-" + (Get-Date -Format yyyyMMdd-HHmmss) + ".json")
& $cli public-snapshot --dry-run
```

Inspect the endpoint list and contact in [public_sources.py](../../src/aegis/public_sources.py). Dry run lists intended SEC and Treasury URLs without retrieval. For an existing **trusted manifest**, select the intended capture by timestamp from `Get-ChildItem "$privateRoot\data\public\snapshot-*.json"`. Copy its full path into `$manifest`. Run `& $cli public-snapshot --manifest $manifest --output $candidate`. This replays local inputs and writes derived Parquet beside the manifest. Preserve the original folder first.

For **explicitly authorized connected capture only**, use a fresh PowerShell session with the same variables and no existing network override. This requests the entire configured issuer set and two Treasury years. No hosted inference or provider key is required. Allow time for source throttling. Do not run routinely or on a metered provider account.

```powershell
if (Test-Path Env:AEGIS_NETWORK) { throw 'Use a clean session' }
if (Test-Path $candidate) { throw 'Choose a fresh candidate' }
Push-Location -LiteralPath $privateRoot
try {
    $env:AEGIS_NETWORK = 'authorized'
    & $cli public-snapshot --online --output $candidate
    if ($LASTEXITCODE) { throw 'Capture failed. Preserve the previous snapshot.' }
} finally {
    Remove-Item Env:AEGIS_NETWORK -ErrorAction SilentlyContinue
    Pop-Location
}
```

Expect a manifest path, issuer, quarter and curve counts. Stop on denial, quota, hash or reconciliation failure. Compare the candidate to prior CIKs, accessions, fiscal dates, flags, margins, cash flow, rate dates and source hashes. Investigate additions, removals and restatements. Archive old and new versions outside the website. Follow [site review](../website/WEBSITE_MAINTENANCE.md) only after human approval. This command does not refresh bonds. [The bond loader](../../src/aegis/bonds.py) pins four filings and hashes. Advancing its observation date requires reviewing new filings, updating the mapping and tests, and separately approving the new sample. No generic live bond refresh exists.
