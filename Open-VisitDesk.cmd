@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
set "RUNTIME=python"
if exist "..\.venv\Scripts\python.exe" set "RUNTIME=..\.venv\Scripts\python.exe"
if exist ".venv\Scripts\python.exe" set "RUNTIME=.venv\Scripts\python.exe"
echo Starting the VisitDesk simulator. Press Ctrl+C here to stop it.
"%RUNTIME%" -m dispatch.web --port 0 --open
if errorlevel 1 (
  echo Check the Python setup instructions in README.md.
  pause
)
