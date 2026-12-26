@echo off
rem Double-click to start Jarvis. The first run installs what it needs.
cd /d "%~dp0"
where py >nul 2>nul && (set "PYTHON=py -3") || (set "PYTHON=python")
if not exist .env copy .env.example .env >nul
if not exist .venv\Scripts\python.exe (
  echo Setting up Jarvis. The first run can take a few minutes.
  %PYTHON% -m venv .venv || goto failed
)
fc /b requirements.txt .venv\installed.txt >nul 2>nul || (
  .venv\Scripts\python -m pip install --disable-pip-version-check -r requirements.txt || goto failed
  copy /y requirements.txt .venv\installed.txt >nul
)
.venv\Scripts\python main.py %*
if errorlevel 1 if "%~1"=="" pause
exit /b
:failed
echo Setup failed. Check that Python 3.10 or newer is installed and the internet is working.
if "%~1"=="" pause
exit /b 1
