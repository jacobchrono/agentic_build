$ErrorActionPreference = 'Stop'
if (!$args.Count -or $args[0] -in @('help','--help','-h')) {
    Write-Output @"
Aegis | local research only
data status | data --help    inspect frozen financial evidence offline
data analyze | data issues   historical statements, ratios and reconciliation
data forecast [symbol]       illustrative operating scenarios and holdouts
dashboard                    cached website at http://127.0.0.1:8000 (Ctrl+C)
doctor | inventory           private health checks | read-only coverage
start | health | status | stop   private console on port 3000 (foreground)
research | value PFE         private HTML draft | valuation JSON
lab [--validate]             synthetic modeling lab on loopback port 8765
reports | demo               synthetic reports | one mock committee cycle
ops history | ops trace ID | ops verify ID
test                         offline pytest suite
backup NEW_PATH --authorized | restore SOURCE NEW_PATH
See documentation/operations/OPERATING_MANUAL.md for prerequisites and recovery.
"@
    exit 0
}
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $python -PathType Leaf)) {
    $python = Join-Path $PSScriptRoot '.offline-env\Scripts\python.exe'
}
if ($args[0] -eq 'dashboard') {
    if (!(Test-Path -LiteralPath $python -PathType Leaf)) {
        $python = (Get-Command python.exe -CommandType Application).Source
    }
    & $python -I -B -X utf8 (Join-Path $PSScriptRoot 'scripts/check_site.py') --serve
    exit $LASTEXITCODE
}
if (!(Test-Path -LiteralPath $python -PathType Leaf)) {
    throw 'No Aegis environment. Follow documentation/getting-started/INSTALLATION.md.'
}
if ($args[0] -eq 'test') { $args[0] = 'verify' }
& $python -I -B -X utf8 (Join-Path $PSScriptRoot 'offline.py') @args
exit $LASTEXITCODE
