@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set PYTHONUTF8=1
python -B tools/zn.py start %*
if errorlevel 1 (pause & exit /b 1)
