@echo off
setlocal
cd /d "%~dp0frontend"
where npm >nul 2>nul
if errorlevel 1 (
    if exist "C:\project\npm.cmd" set "PATH=C:\project;%PATH%"
    if exist "C:\Program Files\nodejs\npm.cmd" set "PATH=C:\Program Files\nodejs;%PATH%"
)
echo Starting GitContext-AI React Frontend on http://127.0.0.1:5173 ...
call npm run dev
if errorlevel 1 (
    echo [ERROR] Failed to start Vite dev server. Ensure Node.js and npm dependencies are installed.
    exit /b 1
)
