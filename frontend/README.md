# SmartFleet Frontend (Phase 1)

Vite + React + TypeScript dashboard foundation.

## Run

```bash
cd frontend
npm install
cp .env.example .env   # optional; leave VITE_API_BASE_URL empty to use the Vite proxy
npm run dev
```

Open http://localhost:5173. The dev server proxies `/api` to the FastAPI backend at http://127.0.0.1:8000.

## Build

```bash
npm run build
npm run preview
```

## Structure

- `src/api` — Axios client and config
- `src/components/layout` — Sidebar, Topbar, AppLayout
- `src/components/ui` — reusable UI primitives
- `src/pages` — routed pages (placeholders in Phase 1)
- `src/context` — theme context
- `src/utils` — helpers

No domain/business functionality is implemented in Phase 1.