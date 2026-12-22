# PRABANDH system flow

Simulator (gates, stations, food, rooms)
  -> FastAPI: XGBoost forecast, risk levels, NetworkX route, OR-Tools plan, incentive choice
  -> WebSocket -> attendee, organizer and partner screens
  -> user actions go back over REST, change the data, and are saved in state.json

1. Attendee: sign up > pick gate > route on map, stadium and graph > I'm stuck > offer > Accept
2. Organizer: Dashboard > Predictions > Gates or Plan > Impact > Requests
3. Incident: attendee reports > organizer responds and resolves > attendee sees status
4. Rooms: attendee requests > partner confirms > counts update
5. Event control: phase or announcement > all screens update
6. Agents: n8n (optional) triggers watcher, concierge and ask; without n8n the backend runs them

## Against the PRD/TRD
Working: three roles, live map, stadium, forecasts, plan with approval, what-if, incentives, incidents,
impact log, agent activity and runs, food and station signals, graph view and subgraph API.
Partial: chat (Groq over live data, not GraphRAG), n8n (triggers only), Neo4j (optional mirror for the graph),
login (signed token without expiry, not JWT), alerts (browser only), partner portal (no redistribution accept).
Not built: React Native app, Next.js, PostgreSQL/PostGIS, Redis, Docker, Firebase push,
event/hotel/transport registration, threshold settings.
