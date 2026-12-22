# How to use PRABANDH
Admin sign-up: choose "Organizer (admin)" and enter the code PRABANDH-ADMIN (or the ADMIN_CODE you set in backend/.env).

Attendee: Sign up > Get me out (pick gate, follow map) > I'm stuck > Accept route. Report a problem; Book a room; Food and transport shows shortest queues.
Organizer: Dashboard > Predictions > Gates (Divert people, Send stewards) > Plan and what-if > Incidents (Responding, Resolved) > Event control (phase, announcement) > Impact > Analytics.
Partner: Sign up > Rooms (set free rooms) > Bookings (Confirm).

Try it with three windows: organizer, attendee (private window), partner (second private window). Anything one does appears in the others within a few seconds.
Map: use the layer button (top right of the map) for Street, Dark or Satellite. Needs internet.
Dashboard has a Run demo scenario button that fills Gates, Incidents, Requests, Impact and Bookings with synthetic data.

Location: Get me out > Use my location (needs localhost or HTTPS). On a laptop, use "Try test location".
Data and model (organizer): Play sample match, upload your own CSV, or send gate counts to POST /ingest with the X-Ingest-Key header. The top bar always shows the data source.
Dashboard: Play match replay / Stop replay switches between synthetic and replayed numbers.
