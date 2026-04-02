@echo off
setlocal

cd /d "%~dp0"

if not exist ".venv" (
  py -m venv .venv
)

call .venv\Scripts\activate
python -m pip install --upgrade pip >nul
pip install -r requirements.txt

set "PORT=8001"
if not "%1"=="" set "PORT=%1"

uvicorn app.main:app --host 0.0.0.0 --port %PORT%
