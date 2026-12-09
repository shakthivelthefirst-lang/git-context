# GitContext-AI — Project Setup Guide

## 1. Prerequisites
- Python 3.10+ (tested on Python 3.14.10)
- Node.js LTS + npm (tested on Node v26.14.0, npm 11.21.3)

## 2. Install Dependencies
```powershell
pip install -r requirements.txt
cd frontend
npm install
npm run build
```

## 3. Launch the Application (Windows)
- **Full Stack (Recommended)**: Double-click or run `start_app.bat`
  - Backend API & OpenAPI Docs: `http://127.0.0.1:8000/api/docs`
  - React Frontend: `http://127.0.0.1:5173`
- **Backend Only (serves built `frontend/dist` SPA too)**: `start_backend.bat` (or `python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000`)
- **Frontend Dev Only**: `start_frontend.bat`

## 4. Run Tests
```powershell
python -m unittest discover -s tests -v
```
All 89 tests run offline using isolated temporary SQLite databases.
