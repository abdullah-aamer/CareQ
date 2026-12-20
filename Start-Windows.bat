@echo off
setlocal
cd /d "%~dp0"
echo CareQ - Clinic appointments and live queue
echo 1. Standard mode - current time (UTC+5)
echo 2. Practice mode - separate data, clinic time fixed at 10 AM for demonstrations
choice /c 12 /n /m "Select mode (1/2): "
set "MODE="
if errorlevel 2 set "MODE=--demo"
set "ENV_DIR=%LOCALAPPDATA%\CareQ\venv"
if exist "%ENV_DIR%\Scripts\python.exe" goto deps
where py >nul 2>nul
if errorlevel 1 (
 python -m venv "%ENV_DIR%"
) else (
 py -3 -m venv "%ENV_DIR%"
)
if errorlevel 1 goto fail
:deps
"%ENV_DIR%\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto fail
"%ENV_DIR%\Scripts\python.exe" run.py %MODE% --open
if errorlevel 1 goto fail
exit /b 0
:fail
echo Setup failed. Check Python 3.12, Internet access for first install, and README.md.
pause
exit /b 1
