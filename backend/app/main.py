from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .db import init_db
from .guard import llm, secrets_pii
from .tools import db as company_db
from .routers import agent, approvals, auth, dev, events, guard, misc, report
from .ws import broadcaster


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    company_db.seed()
    secrets_pii.find_secrets("warmup_token=abcdef123456")  # load detect-secrets plugins now, not on the first call
    print(f"PEKKA Guard: local LLM {'ready' if llm.probe() else 'unavailable, rules only'}")
    yield


app = FastAPI(title="PEKKA Guard", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for r in (auth, guard, agent, approvals, events, misc, dev, report):
    app.include_router(r.router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.websocket("/ws/events")
async def ws_events(ws: WebSocket) -> None:
    await broadcaster.connect(ws)
    try:
        while True:
            await ws.receive_text()  # keep-alive; clients don't need to send anything
    except WebSocketDisconnect:
        broadcaster.disconnect(ws)
