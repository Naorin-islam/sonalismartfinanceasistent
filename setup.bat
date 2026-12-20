@echo off
echo ============================================
echo  Sonali Bank AI Chatbot - One-Time Setup
echo ============================================
echo.

python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python is not installed or not on PATH.
    echo Install Python 3.10-3.12 from https://www.python.org/downloads/
    pause
    exit /b 1
)

if not exist ".venv" (
    echo [1/4] Creating virtual environment...
    python -m venv .venv
)

echo [2/4] Installing Python dependencies...
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Dependency installation failed.
    pause
    exit /b 1
)

echo [3/4] Checking branch and ATM database...
if not exist "storage\locations.db" (
    python scripts\build_locations.py
) else (
    echo     storage\locations.db already ready.
)

echo [4/4] Building ChromaDB knowledge base...
python scripts\build_knowledge_base.py
if errorlevel 1 (
    echo [ERROR] Knowledge base build failed.
    pause
    exit /b 1
)

echo.
echo ============================================
echo  SETUP COMPLETE!
echo  Make sure Ollama is running and run:
echo      ollama pull qwen2.5:7b
echo  Then double-click run.bat to start the app.
echo ============================================
pause
