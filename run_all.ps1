# Runs the whole Zippto Night Owl project end to end, from any folder.
#   .\run_all.ps1            -> pipeline, cross-check, margin, experiment, dashboard data
#   .\run_all.ps1 -Dashboard -> the same, then starts the dashboard at http://localhost:5173
param([switch]$Dashboard)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$py = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'

if (-not (Test-Path $py)) {
    Write-Host '== Creating virtual environment (.venv) and installing requirements' -ForegroundColor Cyan
    python -m venv .venv
    & $py -m pip install -q -r requirements.txt
}

$steps = @(
    @('1/6 Cleaning + 12 answers   (sql/01_clean.sql, sql/02_model.sql, sql/questions)', 'src\run_pipeline.py'),
    @('2/6 Independent pandas cross-check', 'src\crosscheck.py'),
    @('3/6 Unit economics (M2)', 'src\unit_economics.py'),
    @('4/6 Experiment readout (M4)', 'src\experiment.py'),
    @('5/6 Dashboard data export', 'src\export_dashboard_data.py'),
    @('6/6 Report with CFO memo (PDF)', 'src\build_report.py')
)
foreach ($s in $steps) {
    Write-Host "`n== $($s[0])" -ForegroundColor Cyan
    & $py $s[1]
    if ($LASTEXITCODE -ne 0) { throw "Step failed: $($s[1])" }
}
Write-Host "`nDone. Reports: outputs\answers.md, data_quality.md, unit_economics.md, experiment.md, report.pdf" -ForegroundColor Green

if ($Dashboard) {
    Set-Location (Join-Path $PSScriptRoot 'dashboard')
    if (-not (Test-Path 'node_modules')) { npm install }
    npm run dev -- --port 5173
}
