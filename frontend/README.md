# SafeRoute AI frontend

The frontend includes the responsive operations dashboard, Live Hazard Map, Report a Hazard, Incident Management, Route Intelligence, Agent Command Center, Knowledge Center, Route Reports, and Settings. The pages use the existing `/api/v1` FastAPI contracts for hazards, route assessments, agent traces, and knowledge documents. Route history listing, incident verification mutations, and account profiles are not available in the backend. Route Reports remembers assessment IDs locally and reloads report data from the saved-assessment endpoint; profile and display preferences stay in this browser.

## Run locally

Use Node.js 22.12 or newer. From this directory:

```powershell
npm install
Copy-Item .env.example .env.local
npm run dev
```

The default API base is `http://localhost:8000/api/v1`. Change `VITE_API_BASE_URL` in `.env.local` when the backend runs at another address. Configure the backend CORS origins to include `http://localhost:5173`.

## Build

```powershell
npm run build
```

## Tests

```powershell
npm test
```

Map markers and route lines are rendered from API hazard coordinates and route GeoJSON. Simulated incidents remain visibly marked. Route scores, hazard proximity, citations, and agent events are displayed only when the backend returns them.

No frontend code calls endpoints that are absent from the current FastAPI OpenAPI schema. The Overview navigation item opens the Operations Dashboard.
