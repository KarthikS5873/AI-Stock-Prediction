@echo off
setlocal
set "FOLIO_SUPABASE=1"
if /i "%~1"=="--sqlite" set "FOLIO_SUPABASE=0"
cd /d "%~dp0backend"
if not exist "..\.venv\Scripts\python.exe" (
  echo Follow the installation steps in README.md first.
  exit /b 1
)
if not exist "..\frontend\dist\index.html" (
  echo Run npm run build in frontend first.
  exit /b 1
)
set "FOLIO_REFRESH=1"
set "OMP_NUM_THREADS=2"
echo Open http://127.0.0.1:8000 after startup. Press Ctrl+C to stop.
"..\.venv\Scripts\python.exe" -m uvicorn main:app --host 127.0.0.1 --port 8000
