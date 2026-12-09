# GitContext-AI — Clean-Machine Installation & Startup Guide

## 1. Prerequisites
- **OS**: Windows 10/11 (tested on Windows)
- **Python**: 3.10+ (tested on Python 3.14.10)
- **Node.js**: LTS + npm (tested on Node v26.14.0, npm 11.21.3)
- **Browser**: Google Chrome or Microsoft Edge (for viewing the UI)

## 2. Setup Steps
1. **Create & Activate Virtual Environment**:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
2. **Install Python Dependencies**:
   ```powershell
   pip install -r requirements.txt
   ```
3. **Install & Build Frontend**:
   ```powershell
   cd frontend
   npm install
   npm run build
   cd ..
   ```
4. **Configure Environment (`.env`)**:
   ```powershell
   Copy-Item .env.example .env
   ```
   Keep `LLM_PROVIDER=offline` and `SQLITE_PATH=gitcontext.db` for offline deterministic execution.

## 3. Startup & Health Verification
- **Combined Launch**: Run `start_app.bat` (starts FastAPI on `http://127.0.0.1:8000` and Vite on `http://127.0.0.1:5173`).
- **Separate Launch**: Run `start_backend.bat` and `start_frontend.bat`.
- **Health Check**: Open `http://127.0.0.1:8000/api/health` (expected `{"status": "ok", ...}`) and `http://127.0.0.1:5173` in Chrome.
- **Demo**: Open **Demo Center** (`/demo`) and run any scenario.

## 4. Troubleshooting
- **Port `8000` or `5173` in use**: Stop conflicting processes or pass `--port` to `uvicorn`/`vite`.
- **`npm` not found**: Ensure Node.js (`C:\Program Files\nodejs` or `C:\project`) is on `PATH`.
- **Note**: Clean-machine installation *without internet access* (`pip`/`npm` completely offline) was `NOT TESTED`.
