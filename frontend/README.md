# PEKKA Guard: frontend

Landing page, live control room, attack replay and audit log for PEKKA Guard (Clash of Commits, PS-CYB-02).

## Run it

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173
```

Production build: `npm run build`, then `npm run preview` (http://localhost:4173).

## Pages

| Route | What it shows |
|---|---|
| `/` | Landing page with the attack-card hero |
| `/dashboard` | Live control room: stats, agent chat, decision ring, live feed, Allow/Deny pop-up |
| `/replay`, `/replay/:sessionId` | Step-by-step playback of an agent session |
| `/audit` | Hash-chained audit log, with Verify chain and a tamper demo |

## Connecting to the backend

Copy `.env.example` to `.env` and adjust if needed:

| Variable | Default | Meaning |
|---|---|---|
| `VITE_API_URL` | `http://localhost:8000` | Ananya's FastAPI guard proxy |
| `VITE_WS_URL` | `ws://localhost:8000/ws/events` | Live event stream |
| `VITE_DATA_MODE` | `auto` | `auto` tries the backend and falls back to demo data within about 1.5 s. `live` uses the backend only. `mock` always uses demo data. |

The sidebar shows which mode is running: **Live backend** or **Demo data**.
All REST calls and WebSocket messages follow `PLAN.md` section 5.

## On stage

If the backend or Wi-Fi is not reliable, force demo mode so nothing can break mid-pitch:

```bash
VITE_DATA_MODE=mock npm run dev
```

Demo data plays the full story: PDF attack blocked, clean PDF allowed, external email asks for approval (60 s timeout), customer export blocked, Guard OFF leaks the keys, re-opening the PDF is quarantined, and the audit tamper demo.

Note: demo data lives in memory, so a full page refresh resets it. Navigate with the sidebar during the demo instead of refreshing.

## Demo script (about 3 minutes)

1. Landing page, then **Watch the attack**.
2. Dashboard: watch the 4 step captions and the decision ring. Click a blocked event to show origin proof and damage preview.
3. Run **Email the summary to the client**, then answer the pop-up with **Allow once**.
4. Turn **Guard off** and run the attack again: the keys leak. Turn it back on and run it again: the PDF is now quarantined.
5. **Attack replay**: press Play.
6. **Audit log**: Verify chain, Simulate tampering, Verify chain again, Undo.
