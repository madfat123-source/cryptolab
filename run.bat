@echo off
setlocal EnableExtensions
cd /d "%~dp0" || exit /b 1

set "VENV_PYTHON=.venv\Scripts\python.exe"
set "CHECK_VERSION=import sys; sys.exit(sys.version_info[:2] != (3, 12))"
if exist ".venv" goto validate_env

py -3.12 -c "%CHECK_VERSION%" >nul 2>&1
if not errorlevel 1 (
    py -3.12 -m venv .venv
    goto created
)

call :try_python "%LocalAppData%\Programs\Python\Python312\python.exe"
if not errorlevel 1 goto create_from_path
call :try_python "%ProgramFiles%\Python312\python.exe"
if not errorlevel 1 goto create_from_path
call :try_python python
if not errorlevel 1 goto create_from_path

echo ERROR: Python 3.12 was not found. Install 64-bit Python 3.12 with pip.
goto failed

:try_python
"%~1" -c "%CHECK_VERSION%" >nul 2>&1
if errorlevel 1 exit /b 1
set "BASE_PYTHON=%~1"
exit /b 0

:create_from_path
"%BASE_PYTHON%" -m venv .venv

:created
if errorlevel 1 (
    echo ERROR: Could not create .venv with Python 3.12.
    goto failed
)

:validate_env
"%VENV_PYTHON%" -c "%CHECK_VERSION%" >nul 2>&1
if errorlevel 1 (
    echo ERROR: .venv is incomplete or uses a different Python version.
    echo Close CryptoLab, rename .venv to .venv-backup, and rerun run.bat.
    goto failed
)

"%VENV_PYTHON%" -m pip install --only-binary=:all: -r requirements.txt
if errorlevel 1 (
    echo ERROR: Dependency installation failed. Check package index access and Python architecture.
    goto failed
)

if /i "%~1"=="--setup-only" exit /b 0
"%VENV_PYTHON%" -m streamlit run app.py
if errorlevel 1 goto failed
exit /b 0

:failed
if /i not "%~1"=="--setup-only" pause
exit /b 1
