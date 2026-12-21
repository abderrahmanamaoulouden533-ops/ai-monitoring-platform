@echo off
setlocal

if not exist ".venv\Scripts\activate.bat" (
    echo [run] Virtual environment not found. Run scripts\setup_env.bat first.
    exit /b 1
)

call .venv\Scripts\activate.bat
streamlit run ui\streamlit_app.py --server.port 8501
endlocal