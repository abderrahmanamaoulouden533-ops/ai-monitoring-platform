@echo off
setlocal

if exist ".venv" (
    echo [setup] Virtual environment already exists, skipping creation.
) else (
    echo [setup] Creating virtual environment...
    python -m venv .venv
    if errorlevel 1 (
        echo [setup] Failed to create virtualenv. Is Python installed and on PATH?
        exit /b 1
    )
)

call .venv\Scripts\activate.bat

echo [setup] Upgrading pip...
python -m pip install --upgrade pip

echo [setup] Installing dependencies...
pip install -r requirements-dev.txt

if not exist ".env" (
    copy .env.example .env >nul
    echo [setup] Copied .env.example to .env
)

echo.
echo [setup] Done.
echo Next: scripts\run_api.bat  OR  pytest
endlocal
