# GitContext-AI — Phase 6.1 Dependency Audit

## 1. Python (`requirements.txt`)
- `fastapi>=0.115.0` — active REST API framework
- `uvicorn>=0.30.0` — active ASGI server
- `pydantic>=2.9.0` — active request/response validation
- `httpx>=0.27.0` — active `TestClient` ASGI transport
- **Streamlit**: Completely removed (`streamlit 1.68.0` uninstalled).

## 2. Frontend (`frontend/package.json` & `frontend/package-lock.json`)
- Active runtime deps: `react`, `react-dom`, `react-router-dom`, `@tanstack/react-query`, `@xyflow/react`, `recharts`, `framer-motion`, `lucide-react`.
- Active dev deps: `vite`, `@vitejs/plugin-react`, `typescript`, `tailwindcss`, `postcss`, `autoprefixer`, `@types/react`, `@types/react-dom`.
- `npm install` lockfile preserved; 0 vulnerabilities reported.
- `.gitignore` updated to exclude `frontend/node_modules/` and `frontend/dist/`.
