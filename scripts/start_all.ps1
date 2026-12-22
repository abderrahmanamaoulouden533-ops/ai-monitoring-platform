# Lance les 4 processus du projet dans des fenetres PowerShell separees.
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$venv = Join-Path $root ".venv\Scripts\Activate.ps1"

if (-not (Test-Path $venv)) {
    Write-Host "[start_all] Virtual environment not found. Run scripts\setup_env.bat first."
    exit 1
}

$commands = @(
    "Write-Host '=== Service A (8101) ==='; Set-Location '$root'; . '$venv'; uvicorn simulated_services.service_a.main:app --reload --port 8101",
    "Write-Host '=== Service B (8102) ==='; Set-Location '$root'; . '$venv'; uvicorn simulated_services.service_b.main:app --reload --port 8102",
    "Write-Host '=== Monitoring API (8000) ==='; Set-Location '$root'; . '$venv'; uvicorn app.main:app --reload --port 8000",
    "Write-Host '=== Streamlit UI (8502) ==='; Set-Location '$root'; . '$venv'; streamlit run ui\streamlit_app.py --server.port 8502"
)

foreach ($cmd in $commands) {
    Start-Process powershell -ArgumentList "-NoExit", "-Command", $cmd
}

Write-Host "[start_all] 4 processus lances : A=8101, B=8102, API=8000, UI=8502"
Write-Host "[start_all] Attendez quelques secondes puis ouvrez http://localhost:8502"
