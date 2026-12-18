# Agent operations and oversight

Use PowerShell at the checkout root in the locked environment. The private console never launches a model. `reports` uses the five deterministic Analyst, CIO, Challenge, Risk and Audit steps. `demo` uses scripted IBM answers through the committee engine, including SDK tools. Neither performs hosted inference.

## Inspect and rehearse

Use a fresh terminal with no inherited `AEGIS_STATE`. This example creates disposable private state, runs one mock cycle without a server and reads the resulting evidence. The SDK must be installed. No provider key or network required.

```powershell
$env:AEGIS_HOME = Join-Path $HOME ("aegis-committee-" + [guid]::NewGuid())
.\aegis.ps1 doctor
.\aegis.ps1 demo
.\aegis.ps1 status
$history = .\aegis.ps1 ops history | ConvertFrom-Json
$history | Select-Object id,symbol,state,provider
$run = ($history | Select-Object -First 1).id
if ($run) {
    .\aegis.ps1 ops trace $run
}
```

Expect a mock draft or a diagnostic. Keep traces private. For normal review omit the new home and demo steps and select the intended ID. Check failed tasks, leases, budget holds and evidence timestamps. For an eligible local or hosted draft, run `.\aegis.ps1 ops verify $run` to check lineage and receipts. The verifier requires a live draft and rejects scripted runs by design. Verification cannot establish the quality of an opinion. Stop on unresolved failure. Use `.\aegis.ps1 ops pause all` for a deliberate administrative hold. Preserve the ledger. Never automatically resume restored state.

## Committee boundaries

The [engine](../../src/aegis/ops/engine.py) assigns bounded work. CIO routes and requests revisions. Data checks periods, Fundamentals assesses earnings, Quant examines valuation and risk, Macro reviews rates, News examines filing items, Portfolio assesses paper priorities and Challenge develops counterevidence. Risk, Compliance and Audit hold vetoes. Reporting summarizes a private draft. Only permitted evidence tools and structured results are accepted. Stale filings, incomplete comparables, price risk, unsupported citations or missing cash-yield inputs can block a conclusion.

For **optional local inference only**, arrange an authorized compatible server at `127.0.0.1:8124/v1` separately. Confirm the loaded model, context capacity, local-only processing and no pending unrelated jobs. Set `$env:AEGIS_MODEL` to its actual model ID. In an isolated initialized home with reviewed controls, `.\aegis.ps1 ops submit IBM --kind weekly` queues a research request. `.\aegis.ps1 ops worker --once` processes eligible work until idle. It may process more than one job. Review status and trace after the run. No server or model ships with Aegis. This integration remains unverified. Do not run continuous workers or schedules by default.

The launcher forces offline operation, restricts workers and schedules to one pass and clears paid authorization. The lower-level hosted path requires explicit approval, positive input/output rates and run/month limits, authorized configuration, budget controls and credentials. Never send restricted evidence externally. A human must review the exact draft, evidence, vetoes and hash before any eligible interactive approval. The CLI form is `.\aegis.ps1 ops approve $run $hash`. Approval records a private decision. It does not publish or trade.
