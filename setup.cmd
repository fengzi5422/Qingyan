@echo off
setlocal
cd /d "%~dp0"
if not exist ".cache\temp" mkdir ".cache\temp"
set "TEMP=%CD%\.cache\temp"
set "TMP=%TEMP%"
set "UV_CACHE_DIR=%CD%\.cache\uv"
set "UV_PYTHON_INSTALL_DIR=%CD%\.cache\python"
set "PIP_CACHE_DIR=%CD%\.cache\pip"
set "PYTHONPATH=%CD%\src"
set "PYTHONUTF8=1"
set "PY=.venv\Scripts\python.exe"
set "REQ=requirements.txt"
if /i "%~1"=="--dev" set "REQ=requirements-dev.txt"
where.exe uv >nul 2>&1
if errorlevel 1 goto standard
if not exist "%PY%" uv venv --python 3.12 .venv
if errorlevel 1 goto failed
uv pip install --python "%PY%" -r "%REQ%"
if errorlevel 1 goto failed
goto model
:standard
if not exist "%PY%" py -3.12 -m venv .venv
if not exist "%PY%" python -m venv .venv
if not exist "%PY%" goto failed
"%PY%" -m ensurepip --upgrade
if errorlevel 1 goto failed
"%PY%" -m pip install -r "%REQ%"
if errorlevel 1 goto failed
:model
"%PY%" -m qingyan.model
if errorlevel 1 goto failed
"%PY%" -m qingyan --check
if errorlevel 1 goto failed
echo Ready. Double-click the launcher to start.
exit /b 0
:failed
echo Setup failed. Check Python 3.12 x64, network, and free space.
if /i not "%~1"=="--dev" pause
exit /b 1
