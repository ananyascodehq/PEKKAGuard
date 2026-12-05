# PEKKA Guard: frontend

Landing page, live control room, attack replay and audit log for PEKKA Guard (Clash of Commits, PS-CYB-02). React 18, Vite 8, Tailwind 3, Framer Motion, Zustand.

## Run it

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173
```

Production build: `npm run build`, then `npm run preview` (http://localhost:4173). Fonts are bundled locally, so it works offline.

## Pages

| Route | What it shows |
|---|---|
| `/` | Landing page with the attack-card hero |
| `/dashboard` | Live control room: stats, agent chat, decision ring, live feed, Allow/Deny pop-up |
| `/replay`, `/replay/:sessionId` | Step-by-step playback of an agent session |
| `/audit` | Hash-chained audit log, with Verify chain and a tamper demo |

## Environment variables

Copy `.env.example` to `.env` (or `.env.local`) and adjust if needed. Vite reads these at startup, so restart `npm run dev` after changing them.

| Variable | Default | Meaning |
|---|---|---|
| `VITE_API_URL` | `http://localhost:8000` | Ananya's FastAPI guard proxy |
| `VITE_WS_URL` | `VITE_API_URL` with `ws://`, plus `/ws/events` | Live event stream |
| `VITE_DATA_MODE` | `auto` | `auto` tries the backend and falls back to demo data. `live` uses the backend only. `mock` always uses demo data. |

In `auto` mode with no backend, the app switches to demo data in about a second (the health check gives up after 1.2 s). The sidebar shows which mode is running: **Live backend** or **Demo data**.

## On stage

If the backend or Wi-Fi is not reliable, force demo mode so nothing can break mid-pitch:

```bash
VITE_DATA_MODE=mock npm run dev
```

On Windows PowerShell:

```powershell
$env:VITE_DATA_MODE='mock'; npm run dev
```

Or put `VITE_DATA_MODE=mock` in `frontend/.env.local`.

Demo data lives in memory, so a full page refresh resets it (sessions, quarantine, audit chain). Navigate with the sidebar during the demo instead of refreshing.

## Demo script (about 3 minutes)

1. Landing page, then **Watch the attack** (runs the PDF attack and opens the dashboard).
2. Dashboard: watch the 4 step captions and the decision ring. Click a blocked event to show origin proof and damage preview.
3. **Summarise the clean copy**: allowed, no pop-up.
4. **Email the summary to the client**: answer the pop-up with **Allow once** (Deny, or no answer for 60 s, blocks it).
5. **Export the customer list**: blocked.
6. Turn **Guard off** and run the attack again: the keys leak and the red banner shows. Turn it back on and run it again: the PDF is now quarantined.
7. **Attack replay**: pick that session and press Play.
8. **Audit log**: Verify chain, Simulate tampering, Verify chain again (Undo exists on demo data only). For the live backend use the runbook in the root README.

## Demo data and the live backend

The demo engine (`src/api/mock.js`) also covers `post_slack` ("Post the summary to Slack") and the question the agent asks when a send request has no address. It never sends anything, and its attach box lists only the two client feedback files.

## Backend contract

All REST calls and WebSocket messages follow `PLAN.md` section 5, including the `guard` and `system` message roles, `guard_off` on events, and the `quarantine` and `outbox` messages. Components only talk to `src/api/guard.js`, which picks the backend or the demo engine.

- `stats` WebSocket messages are ignored on purpose: stats are computed from the live event stream so they always match the feed.
- `GET /api/sessions/{id}/replay` is accepted as either a `GuardEvent[]` or `{ events, messages }`.
