# PRABANDH - crowd guidance for DY Patil Stadium
Needs Python 3.11+ and Node 20+. Windows commands below.

## Run
Terminal 1:

    cd backend
    python -m venv .venv
    .venv\Scripts\activate
    pip install -r requirements.txt
    copy .env.example .env
    notepad .env
    uvicorn main:app --port 8000

In .env add GROQ_API_KEY and change SECRET and ADMIN_CODE. Skip the copy step if you already have a .env.

Terminal 2:

    cd frontend
    npm install
    npm run dev

Open the address Vite prints.

## Who does what
- Attendee: Get me out > pick your gate > follow the route > I'm stuck > Accept route.
- Organizer (admin code, default PRABANDH-ADMIN): Dashboard > Respond > Divert or Send stewards > Plan and what-if > Requests.
- Partner: Rooms > set free rooms.

## Demo (normal window = organizer, private window = attendee)
1. Attendee picks a full gate, taps I'm stuck, accepts.
2. Organizer opens Requests and sees that attendee.
3. Organizer sends stewards; the attendee sees the notice on Get me out.

## How it connects
Simulator > FastAPI > WebSocket > React. NetworkX picks the route shown in the steps, map, stadium and graph.

## Optional
- n8n: run `npx n8n`, import and activate the 3 files in n8n/, set N8N_URL=http://127.0.0.1:5678.
- Neo4j: set NEO4J_URI=bolt://localhost:7687 and NEO4J_PASSWORD.

## Checks
With the backend running, in a second terminal in this folder:
`backend\.venv\Scripts\activate` then `python check_features.py` (changes demo data; restart the backend afterwards).

## Be honest with judges
Crowd, hotel and station data is synthetic. Gate positions and walking distances are estimates. No GPS.
The model is trained on synthetic data.
The PRD and TRD in docs/ are renamed only. This is a demo: do not host it publicly.

## Added from PRD/TRD
XGBoost forecasts, OR-Tools plan, simulated incentives, impact log, agent runs, food signal, browser gate alerts, /api/graph/subgraph.
Still not built: React Native app, PostgreSQL/PostGIS, Redis, Firebase push, Docker, event and hotel registration screens, LLM-written Cypher.

## Live features
- Incidents: attendee reports > organizer marks Responding/Resolved > attendee sees it. Routes avoid open reports.
- Event control: phase (entry, show, exit, delayed) changes crowd and station load; announcements reach everyone.
- Rooms: attendee requests > partner confirms > counts update; cancel returns the room.
- Analytics: last 60 readings. State is saved in backend/state.json; reset from Event control.
Full usage steps: docs/HOW_TO_USE.md
