@echo off
setlocal EnableExtensions
cd /d "%~dp0"

if exist ".venv\Scripts\python.exe" goto env_ready

REM Remove only an incomplete environment left by a failed previous setup.
if exist ".venv" (
    echo Removing incomplete .venv folder...
    rmdir /s /q ".venv"
)

echo Searching for Python...

REM 1. Official Python Launcher (works even when python.exe is not in PATH).
where py >nul 2>nul
if not errorlevel 1 (
    echo Trying Python Launcher: py -3
    py -3 -m venv .venv
    if not errorlevel 1 goto env_ready
    echo Python Launcher could not create the environment. Trying other options...
    if exist ".venv" rmdir /s /q ".venv"
)

REM 2. Standard PATH command.
where python >nul 2>nul
if not errorlevel 1 (
    echo Trying: python
    python -m venv .venv
    if not errorlevel 1 goto env_ready
    echo The python command failed to create the environment.
    if exist ".venv" rmdir /s /q ".venv"
)

REM 3. Alternative command name.
where python3 >nul 2>nul
if not errorlevel 1 (
    echo Trying: python3
    python3 -m venv .venv
    if not errorlevel 1 goto env_ready
    echo The python3 command failed to create the environment.
    if exist ".venv" rmdir /s /q ".venv"
)

REM 4. Search common per-user and system installation folders.
echo Checking common Python installation folders...
for /d %%P in ("%LocalAppData%\Programs\Python\Python*") do (
    if exist "%%~fP\python.exe" (
        echo Trying: %%~fP\python.exe
        call :try_python "%%~fP\python.exe"
        if not errorlevel 1 goto env_ready
    )
)
for /d %%P in ("%ProgramFiles%\Python*") do (
    if exist "%%~fP\python.exe" (
        echo Trying: %%~fP\python.exe
        call :try_python "%%~fP\python.exe"
        if not errorlevel 1 goto env_ready
    )
)
if defined ProgramFiles(x86) (
    for /d %%P in ("%ProgramFiles(x86)%\Python*") do (
        if exist "%%~fP\python.exe" (
            echo Trying: %%~fP\python.exe
            call :try_python "%%~fP\python.exe"
            if not errorlevel 1 goto env_ready
        )
    )
)

echo.
echo ERROR: Could not find a working Python installation or create .venv.
echo.
echo --- Python Launcher installations ---
py -0p 2>&1
echo.
echo --- Python command location ---
where python 2>&1
echo.
echo --- Python Launcher location ---
where py 2>&1
echo.
echo --- Python version ---
python --version 2>&1
echo.
echo Check that Python 3.10 or newer is installed.
echo In the Python installer, enable "pip" and "venv".
echo If Python was just installed, restart GitHub Desktop and try again.
echo.
pause
exit /b 1

:try_python
"%~1" -m venv .venv
if errorlevel 1 (
    if exist ".venv" rmdir /s /q ".venv"
    exit /b 1
)
exit /b 0

:env_ready
echo.
echo Python environment is ready.
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
    echo.
    echo ERROR: Dependency installation failed.
    echo Check your internet connection and requirements.txt.
    pause
    exit /b 1
)
echo.
echo Starting CryptoLab...
".venv\Scripts\python.exe" -m streamlit run app.py
pause
