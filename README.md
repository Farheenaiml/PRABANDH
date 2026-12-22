# PRABANDH

PRABANDH is a crowd-guidance and event-operations demo for DY Patil Stadium. It combines a simulated venue feed, crowd forecasts, route suggestions, attendee assistance, incident reports, and organizer actions in a live web interface.

> **Demo and safety notice:** Crowd, hotel, food, and transit values are synthetic unless an operator explicitly posts counts to the ingestion API. Venue coordinates and walking distances are estimates. This application does not contact emergency services, dispatch staff, or validate the safety of a route. Do not rely on it for a real event or emergency response. In an emergency, contact local emergency services and venue staff.

## Contents

- [What it does](#what-it-does)
- [Architecture](#architecture)
- [Data and algorithms](#data-and-algorithms)
- [User journeys](#user-journeys)
- [Technology](#technology)
- [Repository layout](#repository-layout)
- [Run locally](#run-locally)
- [Configuration](#configuration)
- [HTTP and WebSocket API](#http-and-websocket-api)
- [Live data and replay](#live-data-and-replay)
- [Deploy on Render and Vercel](#deploy-on-render-and-vercel)
- [Persistence, security, and limitations](#persistence-security-and-limitations)
- [Validation and troubleshooting](#validation-and-troubleshooting)
- [Additional documentation](#additional-documentation)

## What it does

The interface has three roles:

| Role | Main capabilities |
| --- | --- |
| **Attendee** | View gate crowding and routes; ask the assistant; request an alternative route; report a problem; view food and transit queues; request a room; optionally share the browser's current location to find the nearest modeled gate. |
| **Organizer** | Monitor live gate forecasts, incidents, requests, station and food signals; divert simulated visitors; send notices; close or reopen a gate; propose and approve a redistribution plan; change the event phase; publish an announcement; inspect impact and replay data. |
| **Partner** | Update modeled room availability, review room requests, and confirm bookings. |

Other included functions:

- An eight-gate simulator and a WebSocket feed that pushes state to connected browsers.
- A 3D stadium visualization, venue graph, and map with Street, Dark, and Satellite layers.
- A Groq-backed natural-language assistant with an offline fallback.
- A sample-match replay, CSV upload, and authenticated gate-count ingestion endpoint.
- Optional n8n agent webhooks and an optional Neo4j graph mirror.

All modeled offers, room reservations, staff actions, and diversions are demonstrations; they do not contact real businesses, visitors, or venue systems.

## Architecture

### Runtime and data flow

```mermaid
flowchart LR
    Browser["Browser<br/>React UI, map and stadium"]
    API["FastAPI application"]
    Simulator["Crowd and service simulator"]
    Forecast["XGBoost forecasts"]
    Optimizer["OR-Tools min-cost flow"]
    Routing["NetworkX routing"]
    SQLite[("SQLite<br/>users.db")]
    State[("JSON state<br/>state.json")]
    Groq["Groq API<br/>optional"]
    N8N["n8n webhooks<br/>optional"]
    Neo4j["Neo4j graph mirror<br/>optional"]

    Browser -->|"REST: sign-in and actions"| API
    API -->|"WebSocket: live state"| Browser
    Simulator --> API
    API --> Forecast
    API --> Optimizer
    API --> Routing
    API --> SQLite
    API --> State
    API -. "assistant requests" .-> Groq
    API -. "watch, concierge, ask" .-> N8N
    API -. "graph read/write" .-> Neo4j
```

In local development, Vite serves the frontend and proxies `/api/*` and WebSocket traffic to the backend at `127.0.0.1:8000`, removing the `/api` prefix. In production, `VITE_API_URL` points the browser directly at the Render service; FastAPI CORS is restricted to the configured `FRONTEND_ORIGINS`.

### Request and update cycle

```mermaid
sequenceDiagram
    participant UI as React browser
    participant API as FastAPI
    participant Sim as Simulator and models
    participant Store as SQLite and JSON
    UI->>API: Open /ws
    API-->>UI: Initial state snapshot
    loop About every 3 seconds
        Sim->>API: Update synthetic state and forecasts
        API-->>UI: Push updated state over WebSocket
    end
    UI->>API: Authenticated REST action
    API->>Store: Persist supported user and demo state
    API-->>UI: Action result
    API-->>UI: Updated state over WebSocket
```

The simulator and models run inside the backend process. WebSocket connections receive state snapshots; REST endpoints perform sign-up, sign-in, and user actions. The `state.json` file and SQLite database are local files, not a shared or managed database.

## Data and algorithms

### Modeled venue

The backend starts with eight gates, each with a modeled capacity of 6,000, plus sample hotels, transit stations, and food courts. These values are fixtures for the demo. They are not verified measurements of current venue operations.

### Crowd simulation and forecasts

- When there is no recent external feed or replay, the backend updates modeled gate and transit counts approximately every three seconds.
- The displayed forecast horizons are 15, 30, and 60 event minutes. Forecasts are generated by an XGBoost model trained at startup on generated synthetic examples.
- When enough live-ingestion or replay history is available, the backend can train a separate model on that history. It periodically attempts retraining and reports sample counts and error estimates in the Data and model view.
- Synthetic data, fixed confidence estimates, and the sample match are for demonstration. The model has not been validated for public-safety decisions.

### Routes and redistribution

- NetworkX builds a graph of the venue, gates, hotels, and transit points. Route selection considers modeled gate load, closed gates, and unresolved incident reports.
- The graph layout and venue coordinates are illustrative. A route is not a surveyed or safety-certified walking path.
- OR-Tools min-cost flow proposes how to move modeled visitors from gates above 70% of capacity toward gates below that threshold. Organizers must explicitly approve the proposed plan before its counts change.
- Gate diversion, closure, surge, and steward actions modify only the demo's modeled state.

### Assistant and agents

- The Ask assistant sends a short question and a snapshot of modeled facts to Groq when `GROQ_API_KEY` is configured. Otherwise, or if the request fails, it returns an offline least-crowded-gate answer.
- The `watch`, `concierge`, and `ask` agent flows run locally by default. If `N8N_URL` is configured, the backend attempts a matching n8n webhook and falls back to local execution if n8n is unavailable.
- Incentive offers and acceptance likelihoods are simulated from in-memory counts; they do not represent real inventory or measured user behavior.
- If `NEO4J_URI` is configured, the venue graph function attempts to mirror and query the modeled graph in Neo4j. Otherwise, it uses an in-memory graph.

## User journeys

### Attendee

1. Sign up as an attendee and accept the consent checkbox.
2. Open **Get me out**, choose a gate or use the optional browser location action, and review the route.
3. If stuck, request a suggested route and optionally accept the simulated offer.
4. Report a modeled incident, view service queues, or request a room.
5. Use **Ask** to ask a question about the current simulated data.

### Organizer

1. Sign up as an organizer using `ADMIN_CODE`.
2. Check the Dashboard, Predictions, Incidents, and Requests pages.
3. Use Gates to simulate diversion or steward notices.
4. Generate a plan, review the moves, then approve or reject it.
5. Use What-if and Event control to model gate changes, phases, and announcements.
6. Review Impact, Analytics, and Data and model to understand the demo state.

### Partner

1. Sign up as a partner.
2. Update free room counts in Rooms.
3. Review and confirm requests in Bookings.

The interface includes a **Run demo scenario** action for organizers to populate requests, incidents, and other dashboard views with synthetic examples.

## Technology

| Area | Technologies |
| --- | --- |
| Frontend | React 18, Vite 5, Three.js, Leaflet |
| Backend | Python, FastAPI, Uvicorn, HTTPX |
| Forecasting and planning | XGBoost, NumPy, OR-Tools |
| Graph and routing | NetworkX; optional Neo4j driver |
| Storage | Python SQLite (`users.db`) and JSON state (`state.json`) |
| Optional orchestration | n8n webhook workflows in `n8n/` |
| Hosting configuration | Render Blueprint (`render.yaml`) and Vercel frontend project settings |

## Repository layout

```text
.
|-- backend/
|   |-- main.py                 # API, simulation, model, persistence and integrations
|   |-- requirements.txt        # Python dependencies
|   |-- .env.example            # Backend configuration template
|   `-- sample_match.csv        # Synthetic replay input
|-- frontend/
|   |-- src/
|   |   |-- api.js              # Production API and WebSocket URL handling
|   |   |-- main.jsx            # App shell, role views and navigation
|   |   |-- ui.jsx              # Shared UI, live feed, map, graph and assistant
|   |   |-- Features.jsx        # Incidents, rooms, bookings and analytics
|   |   |-- Insights.jsx        # Forecasts, data, impact and service views
|   |   |-- Stadium.jsx         # Three.js stadium rendering
|   |   `-- style.css           # Application styles
|   |-- package.json
|   |-- package-lock.json
|   `-- vite.config.js          # Local API and WebSocket proxy
|-- docs/
|   |-- FLOW.md                 # System flow and scope against the PRD/TRD
|   `-- HOW_TO_USE.md           # Guided role-by-role usage
|-- n8n/                        # Optional ask, concierge and watch workflows
|-- render.yaml                 # Free Render backend Blueprint
|-- check_features.py           # Backend integration smoke test
|-- test_ui.py                  # Selenium browser smoke test
`-- README.md
```

Runtime files such as `backend/users.db` and `backend/state.json`, virtual environments, `node_modules`, and `.env` files are ignored by Git.

## Run locally

Requirements: Python 3.11 or newer and Node.js 20 or newer. The Render Blueprint currently pins Python 3.12.10.

### 1. Start the backend (Windows PowerShell)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `backend\.env` as needed. Set `GROQ_API_KEY` for Groq chat; leave it empty to use offline mode. Change the development defaults for `SECRET`, `AGENT_KEY`, and `ADMIN_CODE` before exposing the service beyond localhost. Then start the API:

```powershell
.\.venv\Scripts\python.exe -m uvicorn main:app --port 8000
```

Keep this terminal open. API documentation is available at [http://localhost:8000/docs](http://localhost:8000/docs).

### 2. Start the frontend

Open a second terminal:

```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

Open the local URL printed by Vite, normally [http://localhost:5173](http://localhost:5173). Leave both terminals running. The local proxy forwards REST and WebSocket requests to the backend.

### Create an organizer account

Choose **Organizer (admin)** during sign-up and enter the value of `ADMIN_CODE`. For local development the example defaults to `PRABANDH-ADMIN`; use a different value in any shared or deployed environment.

## Configuration

Backend values belong in `backend/.env` for local work or in the Render service's environment settings for deployment. Never commit secrets or put server secrets in Vercel's `VITE_*` variables.

| Variable | Required | Purpose |
| --- | --- | --- |
| `GROQ_API_KEY` | No | Enables Groq-backed Ask responses. Empty means offline fallback. Store only on the backend. |
| `GROQ_MODEL` | No | Groq model name; defaults to `openai/gpt-oss-120b`. |
| `SECRET` | Strongly recommended | HMAC signing secret for the app's role-and-user tokens. Changing it invalidates issued tokens. |
| `ADMIN_CODE` | Strongly recommended | Required to create organizer accounts. The local example has a demo default. |
| `AGENT_KEY` | Strongly recommended | Shared key for `/ingest` and `/agents/run/{name}`. Send it in the appropriate request header. |
| `FRONTEND_ORIGINS` | For cross-origin hosting | Comma-separated exact browser origins allowed by CORS, e.g. `https://your-site.vercel.app`. Do not include a path or trailing slash. |
| `N8N_URL` | No | n8n base URL. The backend posts to `/webhook/watch`, `/webhook/concierge`, or `/webhook/ask`. |
| `NEO4J_URI` | No | Enables the optional Neo4j graph mirror when configured. |
| `NEO4J_PASSWORD` | No | Password used with the Neo4j driver. |
| `VITE_API_URL` | Production frontend | Public backend base URL baked into the frontend build, e.g. `https://your-service.onrender.com`. This is a URL, not a secret. Defaults to `/api` for local Vite proxying. |

`backend/.env.example` lists the backend settings. `.env` is ignored by Git; set real deployment secrets in the hosting provider's environment settings.

## HTTP and WebSocket API

The backend exposes unprefixed FastAPI routes. In local development, the Vite proxy maps browser paths like `/api/ask` to backend paths like `/ask`. In production, the frontend uses `VITE_API_URL` directly.

FastAPI's interactive OpenAPI reference is at `/docs`; the schema is at `/openapi.json`.

### Authentication

`POST /signup` creates attendee, organizer, or partner accounts; `POST /login` signs in. Protected requests send `Authorization: Bearer <token>`. The frontend keeps the current user session in browser `sessionStorage`. Attendee sign-up requires consent; organizer sign-up requires `ADMIN_CODE`. `/ask` is available to all three roles.

### Endpoint reference

| Method and path | Access | Purpose |
| --- | --- | --- |
| `POST /signup`, `POST /login` | Public | Create an account or sign in. |
| `GET /network?start=G1`, `GET /graph`, `GET /graph/subgraph?center=V&hops=1` | Public | Get modeled routes, graph, or a graph neighborhood. |
| `WS /ws` | Public | Receive an initial state snapshot and subsequent live updates. |
| `GET /mine` | Signed-in roles | Get the caller's incidents/bookings and history, filtered by role. |
| `GET /requests` | Organizer | List attendee assistance requests. |
| `POST /ask` | Organizer, attendee, partner | Ask about the modeled venue state. JSON body: `{"q":"..."}`. |
| `POST /stuck`, `POST /accept/{offer_id}` | Attendee | Request an alternative route and accept the in-memory offer. |
| `POST /locate` | Attendee | Find the nearest modeled gate from supplied coordinates; location is not saved. |
| `POST /incidents` | Attendee | Report `Crowd crush`, `Medical`, `Lost child`, or `Blocked exit` at a gate. |
| `POST /incidents/{id}/Responding`, `POST /incidents/{id}/Resolved` | Organizer | Update an incident's status. |
| `POST /escalate/{gate}/divert`, `POST /escalate/{gate}/stewards` | Organizer | Simulate a diversion or publish a steward notice. |
| `POST /plan` | Organizer | Generate a proposed redistribution plan. |
| `POST /plan/approve`, `POST /plan/reject` | Organizer | Apply or discard the current plan. |
| `POST /surge/{gate}`, `POST /close/{gate}` | Organizer | Simulate a gate surge or toggle a gate closure. |
| `POST /control` | Organizer | Change event phase and/or publish an announcement. |
| `POST /reset` | Organizer | Reset demo data and in-memory activity. |
| `POST /demo/scenario` | Organizer | Populate the interface with a synthetic demo scenario. |
| `GET /insights` | Organizer | Read impact, agent-run, and incentive summary data. |
| `POST /replay/start`, `POST /replay/stop` | Organizer | Play the sample match or uploaded CSV, or stop replay. |
| `POST /book/{hotel_id}` | Attendee | Request a modeled room. |
| `POST /bookings/{id}/Confirmed` | Partner | Confirm a room request. |
| `POST /bookings/{id}/Cancelled` | Attendee | Cancel the caller's room request. |
| `POST /hotel/{hotel_id}` | Partner | Update modeled room availability; JSON body: `{"rooms":12}`. |
| `POST /ingest` | `X-Ingest-Key` header | Accept external gate counts; JSON body: `{"counts":{"G1":4200,"G2":3100}}`. |
| `POST /agents/run/{name}` (`watch`, `concierge`, or `ask`) | `X-Agent-Key` header | Run one of the supported agent actions directly. |

Exact response fields and validation errors are available in `/docs`. These endpoints manipulate demo data; they are not a production control interface.

## Live data and replay

### Send a count update

An authorized system can post partial gate counts to `POST /ingest`:

```powershell
curl.exe -X POST "http://localhost:8000/ingest" `
  -H "Content-Type: application/json" `
  -H "X-Ingest-Key: YOUR_AGENT_KEY" `
  -d '{"counts":{"G1":4200,"G2":3100}}'
```

Use the same `AGENT_KEY` value as `X-Ingest-Key`. The backend accepts counts for known, open gates, marks the source as live, and pushes the new state to connected clients. If no external counts arrive for 20 seconds, the app returns to synthetic mode.

### Replay a CSV

The Data and model page can replay `backend/sample_match.csv` or a user-uploaded file. Use a header containing gate columns such as:

```csv
minute,G1,G2,G3,G4,G5,G6,G7,G8
0,2400,1800,1200,900,2600,1500,1000,1300
1,2450,1830,1220,920,2650,1520,1020,1320
```

The replay parser requires at least two data rows and allows up to 2,000. Gate values are illustrative people counts. The replay updates the current simulated state; it is not an ingestion of verified historical event records.

## Deploy on Render and Vercel

The repository includes [render.yaml](./render.yaml) for a free Render Python web service and the frontend is configured to read `VITE_API_URL`.

### Render backend

1. In Render, create a Blueprint from this GitHub repository, branch `main`, Blueprint path `render.yaml`.
2. Set `GROQ_API_KEY` to a newly generated Groq key if chat is required. Set `FRONTEND_ORIGINS` temporarily to `http://localhost:5173` if the Vercel domain is not known yet.
3. Render generates `SECRET`, `AGENT_KEY`, and `ADMIN_CODE`. Keep these values private; save the generated organizer code for organizer registration.
4. Deploy the service and copy its public `https://...onrender.com` URL.

### Vercel frontend

1. Import the same repository into Vercel and set **Root Directory** to `frontend`.
2. Use build command `npm run build` and output directory `dist`.
3. Add `VITE_API_URL` with the full Render service origin, with no trailing slash. Set it for the environments you use, then redeploy.
4. After Vercel provides the site URL, replace Render's temporary `FRONTEND_ORIGINS` value with the exact Vercel origin (for example, `https://your-project.vercel.app`) and redeploy the backend. Add additional preview or custom-domain origins as comma-separated values.

The free Render service can spin down after inactivity and take about a minute to wake. Its filesystem is ephemeral; local SQLite users, JSON state, and in-memory data can be lost when the service sleeps, restarts, or redeploys. The app does not currently use a managed database or durable disk.

## Persistence, security, and limitations

- Account records are stored in the local SQLite file `backend/users.db`; passwords are hashed with PBKDF2-HMAC-SHA256.
- Modeled venue state is written to `backend/state.json`. Requests, offers, and some process state are also held in memory.
- Session tokens are HMAC-signed role/user identifiers, not expiring JWTs. There is no password-reset flow, rate limiting, production session-management system, or durable multi-instance database.
- Keep `SECRET`, `ADMIN_CODE`, `AGENT_KEY`, `GROQ_API_KEY`, and Neo4j credentials out of Git and browser code. Never define a secret as a `VITE_*` variable: Vite bundles those values into public JavaScript.
- Use exact trusted origins in `FRONTEND_ORIGINS`. Do not use wildcard CORS for a deployed service.
- Browser geolocation requires user permission and a secure context (HTTPS or localhost). The backend uses submitted coordinates to estimate the nearest modeled gate and does not persist them.
- Public hosting does not make the simulator accurate or safe. Do not use its recommendations for real crowd control, emergency dispatch, bookings, or transport decisions.
- Free hosting limits, cold starts, and loss of local files make this setup suitable for demos and evaluation, not production.

## Validation and troubleshooting

### Production frontend build

```powershell
cd frontend
npm.cmd run build
```

### Backend syntax check

From the repository root, using the backend virtual environment:

```powershell
.\backend\.venv\Scripts\python.exe -m compileall .\backend\main.py
```

### Backend integration smoke test

With the backend running, from the repository root:

```powershell
.\backend\.venv\Scripts\python.exe .\check_features.py
```

This script creates test users and changes demo data; it also calls the chat endpoint. Use it only against a disposable local environment, and reset/restart the backend afterward. `test_ui.py` is an optional Selenium browser smoke test; it requires Selenium, Chrome, and both servers running.

### Common issues

| Symptom | Check |
| --- | --- |
| Frontend says it cannot connect | Confirm the backend is listening on port 8000 and the frontend uses the correct Vite URL. In deployment, check `VITE_API_URL` and redeploy Vercel after changing it. |
| Sign-in or actions return 401 | Sign in again; confirm the role is allowed for the endpoint and that backend `SECRET` has not changed since the token was issued. |
| Browser reports CORS errors | Set Render `FRONTEND_ORIGINS` to the exact Vercel origin, with scheme and hostname but no path; redeploy the backend. |
| Ask uses offline mode | Set a valid `GROQ_API_KEY` in the backend environment, then restart/redeploy the backend. Never place it in Vercel. |
| First request to Render is slow | The free service may be waking from idle. Wait for the service to start and retry. |
| Old frontend says backend is outdated | Restart/redeploy the backend and refresh the browser. The UI checks the live state's version. |

## Additional documentation

- [System flow and implementation scope](./docs/FLOW.md)
- [Role-by-role usage guide](./docs/HOW_TO_USE.md)
- Product and technical reference documents are in `docs/`.
