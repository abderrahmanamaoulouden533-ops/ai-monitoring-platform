@echo off
setlocal

if not exist ".venv\Scripts\activate.bat" (
    echo [run] Virtual environment not found. Run scripts\setup_env.bat first.
    exit /b 1
)

call .venv\Scripts\activate.bat
uvicorn simulated_services.service_a.main:app --reload --port 8101
endlocal