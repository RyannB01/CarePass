@echo off
cd /d "%~dp0"
set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
echo Open http://127.0.0.1:8765/ after startup. Synthetic records only.
"%PY%" serve.py
if errorlevel 1 pause
