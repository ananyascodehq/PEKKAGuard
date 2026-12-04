# PEKKA Guard: frontend

Dashboard for PEKKA Guard, a firewall for AI agent tool calls. React 18, Vite 5, Tailwind 3, Framer Motion, Zustand.

## Run it

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Production build: `npm run build`, then `npm run preview`.

Fonts are bundled locally, so the whole thing works offline.

## Environment variables

Copy `.env.example` to `.env` (or `.env.local`) and edit as needed.

| Variable | Default | What it does |
|---|---|---|
| `VITE_API_URL` | `http://localhost:8000` | Backend REST base URL |
| `VITE_WS_URL` | `VITE_API_URL` with `ws://`, plus `/ws/events` | Backend WebSocket URL |
| `VITE_DATA_MODE` | `auto` | `auto`: try the backend, fall back to demo data. `mock`: always demo data. `live`: backend only, never fall back |

Vite reads these at startup, so restart `npm run dev` after changing them.

## Forcing demo mode on stage

Wi-Fi at venues is unreliable. To guarantee the demo engine runs no matter what:

```bash
VITE_DATA_MODE=mock npm run dev
```

On Windows PowerShell:

```powershell
$env:VITE_DATA_MODE='mock'; npm run dev
```

Or put `VITE_DATA_MODE=mock` in `frontend/.env.local`.

In `auto` mode with no backend running, the app switches to demo data in about a second (the health check gives up after 1.2 s). The sidebar shows **Demo data** when it is on built-in data and **Live backend** when it is connected.

## Pages

- `/`: landing page with the looping attack card
- `/dashboard`: live control room (agent chat, decision ring, live feed, approval pop-up)
- `/replay` and `/replay/:sessionId`: step-by-step incident playback of a session
- `/audit`: hash-chained audit log with verify, simulate tampering and undo (tampering is demo-only)

## Demo order

1. Landing, then **Watch the attack** (runs the PDF attack and opens the dashboard)
2. **Summarise the clean copy**: allowed, no pop-up
3. **Email the summary to the client**: approval pop-up (Allow, Deny, or wait 60 s for an automatic deny)
4. **Export the customer list**: blocked
5. Guard **off**, run the attack: keys leak, red banner
6. Guard **on**, run the attack again: the PDF is quarantined and blocked before it is read
7. **Attack replay**: pick that session and press Play
8. **Audit log**: Verify chain, Simulate tampering, Verify again, Undo

## Backend integration notes

All REST calls and WebSocket messages follow `PLAN.md` section 5. Components only talk to `src/api/guard.js`, which picks the backend or the demo engine. Things to agree with the backend before switching to `live`:

- **`agent_message.role`**: the UI also renders `guard` (the "hidden instruction found" note) and `system` (the end-of-session outcome). `PLAN.md` only lists `user | agent | tool`. Without `guard` and `system`, those story beats will not appear in live mode.
- **`GuardEvent.guard_off`**: when the guard is off, events with `guard_off: true` are shown as "Ran unchecked" in red. Without the field they show as plain "Allowed".
- **`quarantine` WebSocket message**: optional. Without it, the quarantine list only refreshes on page load (`GET /api/quarantine`).
- **`stats` WebSocket message**: ignored on purpose. Stats are computed from the live event stream so they always match the feed.
- **`GET /api/sessions/{id}/replay`**: accepted as either a `GuardEvent[]` or `{ events, messages }`.
