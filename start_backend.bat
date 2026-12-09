@echo off
setlocal
cd /d "%~dp0"
echo Starting GitContext-AI FastAPI Backend on http://127.0.0.1:8000 ...
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
if errorlevel 1 (
    echo [ERROR] Failed to start FastAPI backend. Ensure Python, fastapi, and uvicorn are installed.
    exit /b 1
)
