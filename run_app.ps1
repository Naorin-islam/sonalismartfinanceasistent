# Launch the Sonali Bank AI Chatbot UI.
# Creates a local virtual environment on first run, then starts Streamlit.

$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

$venvPython = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"

if (-not (Test-Path $venvPython)) {
    Write-Host "Creating virtual environment (.venv)..." -ForegroundColor Cyan
    python -m venv .venv
    & $venvPython -m pip install --quiet --upgrade pip
    & $venvPython -m pip install --quiet -r requirements.txt
}

Write-Host "Starting Streamlit on http://127.0.0.1:8501 ..." -ForegroundColor Green
Write-Host "XAMPP wrapper (start Apache first): http://localhost/Ananna php/" -ForegroundColor DarkGray
& $venvPython -m streamlit run app.py --server.address 127.0.0.1
