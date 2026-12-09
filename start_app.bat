@echo off
setlocal
cd /d "%~dp0"
echo Launching GitContext-AI (FastAPI Backend + React Frontend)...
start "GitContext-AI Backend" cmd /k call "%~dp0start_backend.bat"
timeout /t 2 /nobreak >nul
start "GitContext-AI Frontend" cmd /k call "%~dp0start_frontend.bat"
echo Backend:  http://127.0.0.1:8000/api/docs
echo Frontend: http://127.0.0.1:5173
