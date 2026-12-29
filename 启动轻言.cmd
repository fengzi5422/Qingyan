@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" goto setup
if not exist "models\sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2024-07-17\model.int8.onnx" goto setup
goto launch
:setup
call setup.cmd
if errorlevel 1 exit /b 1
:launch
if not exist ".cache\temp" mkdir ".cache\temp"
set "TEMP=%CD%\.cache\temp"
set "TMP=%TEMP%"
set "PYTHONUTF8=1"
set "PYTHONPATH=%CD%\src"
if /i "%~1"=="--check" (
    ".venv\Scripts\python.exe" -m qingyan --check
    exit /b
)
start "" ".venv\Scripts\pythonw.exe" -m qingyan
