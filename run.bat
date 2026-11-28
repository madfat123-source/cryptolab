@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Creating local Python environment...
    where python >nul 2>nul
    if errorlevel 1 (
        echo ERROR: Python was not found in PATH.
        echo Install Python and enable Add python.exe to PATH, then restart GitHub Desktop.
        pause
        exit /b 1
    )
    python -m venv .venv
    if errorlevel 1 (
        echo ERROR: Could not create the virtual environment.
        echo Try running: python -m venv .venv
        pause
        exit /b 1
    )
)
call ".venv\Scripts\activate.bat"
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
    echo ERROR: Dependency installation failed.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" -m streamlit run app.py
pause
