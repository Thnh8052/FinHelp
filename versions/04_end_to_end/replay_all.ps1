# Re-check every final end-to-end result at 0 USD, no GPU: rebuild each request from the stored retrieval, compare it with the stored
# answer (a changed prompt / excerpt / note stops with StaleAnswer), then recompute results/SUMMARY.md. See README.md.
$root = (Resolve-Path "$PSScriptRoot\..\..").Path
$py = Join-Path $root 'backend\.venv\Scripts\python.exe'
if (-not (Test-Path $py)) { $py = 'python' }
Set-Location $PSScriptRoot
$failed = @()
foreach ($cfg in 'single', 'multi') {
    foreach ($rep in 1, 2, 3) {
        Write-Host "== $cfg run $rep (replay)"
        $out = & $py run_e2e.py --config $cfg --repeat $rep --mode replay 2>$null
        if ($LASTEXITCODE -ne 0) { $failed += "$cfg run $rep"; continue }
        $out | Select-String '"(questions|answered|fixed_replies|missing|cost_usd_new)"' | ForEach-Object { $_.Line.Trim() }
    }
}
& $py summarize.py | Out-Null
if ($failed) { Write-Host "FAILED: $($failed -join ', ')"; exit 1 }
Write-Host "All 6 runs replayed with no new call; tables in results\SUMMARY.md"
