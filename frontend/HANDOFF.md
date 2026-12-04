# Frontend handoff (read this before continuing)

Project plan and API contract: `../PLAN.md` (section 5 is the contract).

## Design direction (approved)
- **Linear-style**: dark, very clean, sharp type. Subtle PEKKA touches only (name, purple brand, gold `crown` used sparingly). Do not draw the Clash of Clans PEKKA character (copyrighted); use the shield logo in `components/ui.jsx`.
- Tokens in `tailwind.config.js`: `ink` bg, `surface`/`raised` panels, `line` borders, `fg`/`muted`/`faint` text, `brand` violet, `allow` green, `ask` amber, `block` red.
- Fonts: Geist Variable (UI), Geist Mono (tool calls, args, hashes only). Both bundled locally via @fontsource, so the demo works offline.
- Copy rules: sentence case, plain English ("Blocked: tried to email your API keys to an outsider"), no ALL-CAPS labels, no "→" in buttons.
- Green/amber/red are only for ALLOW/ASK/BLOCK. Purple is only for the brand.
- Respect `prefers-reduced-motion`; keep visible focus states; work at 390px wide.

## Stack
React 18, Vite 5, Tailwind 3, Framer Motion, Zustand, lucide-react, react-router 6.
Run: `cd frontend && npm install && npm run dev` → http://localhost:5173

## Data layer (DONE)
- `src/api/client.js`: REST calls to the backend (PLAN.md section 5).
- `src/api/socket.js`: `/ws/events` with auto-reconnect.
- `src/api/mock.js`: demo engine that emits the same messages as the backend. Scenarios: PDF attack, clean PDF, external email (ASK + approval), customer export (BLOCK), quarantine on re-open, guard-off leak, background traffic from other agents, a seeded historic session (`ses_041`, email attack), demo audit hash chain with tamper/restore/verify.
- `src/api/guard.js`: the only API components use. `VITE_DATA_MODE=auto` tries the backend, falls back to demo data.
- `src/store/useGuardStore.js`: events, sessions, pending approvals, quarantine, outbox; `computeStats`, `buckets`.

## Built (DONE)
- `components/AppShell.jsx`: sidebar (Dashboard, Attack replay, Audit log), Guard on/off switch, connection pill, guard-off banner.
- `components/ApprovalModal.jsx`: Allow/Deny pop-up with 60 s countdown, risk meter, origin proof, damage preview, 5 checks.
- `components/EventDrawer.jsx`: click any event for full details + audit fingerprint + "Replay this session".
- `components/DecisionRing.jsx`: canvas centrepiece (Relay-style). Dots enter from the top, light the 5 check segments around the core, exit to Allowed / Needs approval / Blocked gates. Blocked dots shatter.
- `components/StatStrip.jsx`: 5 stat tiles with sparklines (Revenue-style).
- `components/LiveFeed.jsx`: Ops-console style feed with filters.
- `components/AgentPanel.jsx`: chat with the agent, 4 demo prompts, attachments, inline tool-call chips.
- `components/Evidence.jsx`: CheckBreakdown, OriginProof, DamagePreview.
- `pages/Dashboard.jsx`: stats on top, agent chat left, ring centre with attack step captions, live feed right.

## To build (stubs exist)
1. **`pages/Landing.jsx`** (Ansa-inspired, route `/`):
   - Nav: logo, "How it works", "Checks", button "Open the dashboard" (to `/dashboard`).
   - Hero left: headline about the agent reading everything and PEKKA Guard checking what it does next; one-line explanation; buttons "Open the dashboard" and "Watch the attack".
   - Hero right (the memorable element): 3 tilted violet glass cards (CSS 3D perspective) over giant faint sliding type ("allow ask block" marquee). Front card loops: types a PDF's visible text → hidden white line types in faintly, then gets revealed and highlighted → agent tool call types `read_file("secrets.env")` → scan line sweeps → card turns red, stamp "Blocked in 18 ms" + plain reason → hold → next card rotates forward (safe example turns green "Allowed in 6 ms", external email turns amber "Asked you first"). Loop.
   - Sections: problem ("One hidden line in a PDF. API keys gone in 1.3 seconds." with a 3-step flow), how it works (Agent → Guard with 5 checks → Allow/Ask/Block → Tools, plus audit log/dashboard/replay), the 5 checks as rows (not identical cards), what's different (origin proof, damage preview, source quarantine, each with a small real UI snippet reusing `Evidence.jsx`), targets from the PPT (attack success ≤5%, detection ≥90%, false alarms ≤5%, fast checks ≤50 ms, tampering detected 100%; label them as targets), final CTA, footer "Team PEKKA Problems, Clash of Commits, PS-CYB-02".
   - One orchestrated motion moment (the card), everything else calm.
2. **`pages/Replay.jsx`** (routes `/replay` and `/replay/:sessionId`):
   - Left: list of agent sessions (exclude ids starting with `bg_`), showing prompt, time, counts of blocked/asked/allowed.
   - Right: vertical timeline merging session messages and events by time. Each event expandable with OriginProof, DamagePreview, CheckBreakdown.
   - "Play" button reveals steps one by one (~900 ms each) like an attack replay; "Show all" button.
   - Summary at top: prompt, how many tool calls, how many blocked, whether guard was on.
   - Live mode: use `guard.replay(id)` if the store lacks the session's events.
3. **`pages/AuditLog.jsx`** (route `/audit`):
   - One-line explanation: each row's fingerprint includes the previous row's, so editing any row breaks every link after it.
   - "Verify chain" button → `guard.verifyAudit()` → green "All N rows intact" or red "Tampered at evt_x" and highlight that row.
   - Demo-only (`guard.canTamper()`): "Simulate tampering" (`guard.tamper()`) and "Undo" (`guard.restore()`).
   - Table: time, event id, agent, action (ToolCall), decision badge, risk, short hash, short prev hash. Click row → `useUi.getState().openEvent(id)`.
   - Filter by decision, search by agent/path.
4. **Polish + verify**: run in a browser, check console errors, 390px layout, reduced motion, and the full demo flow (attack, safe, external email approval, guard off leak, quarantine re-open, tamper + verify).
