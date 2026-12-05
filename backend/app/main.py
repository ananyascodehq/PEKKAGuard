import secrets
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import approval
from .config import settings
from .db import init_db
from .limits import BodySizeLimit
from .guard import llm, secrets_pii
from .tools import db as company_db
from .tools import delivery
from .routers import agent, approvals, auth, dev, events, guard, misc, report
from .ws import broadcaster


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    if blocked := approval.expire_orphans():
        print(f"PEKKA Guard: blocked {blocked} approval(s) left waiting by the last run")
    if not settings.operator_token:  # never run open: make one for this process and show it
        settings.operator_token = secrets.token_urlsafe(24)
        print(f"PEKKA Guard: operator token for this run (set OPERATOR_TOKEN to keep one): "
              f"{settings.operator_token}", flush=True)
    company_db.seed()
    print(f"PEKKA Guard: {delivery.status()}", flush=True)
    secrets_pii.find_secrets("warmup_token=abcdef123456")  # load detect-secrets plugins now, not on the first call
    print(f"PEKKA Guard: local LLM {'ready' if llm.probe() else 'unavailable, rules only'}")
    yield


MAX_WS_MESSAGE = 1024

app = FastAPI(title="PEKKA Guard", version="0.1.0", lifespan=lifespan)

app.add_middleware(BodySizeLimit)  # added first so CORS wraps it and a 413 is readable
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for r in (auth, guard, agent, approvals, events, misc, dev, report):
    app.include_router(r.router)


@app.exception_handler(RequestValidationError)
async def invalid_request(_: Request, exc: RequestValidationError) -> JSONResponse:
    """422 without echoing the input back: malformed text there would turn the reply into a 500."""
    def clean(value: object) -> str:
        return str(value).encode("utf-8", "replace").decode("utf-8")

    errors = [{"type": e["type"], "loc": [clean(part) for part in e["loc"]], "msg": clean(e["msg"])}
              for e in exc.errors()]
    return JSONResponse({"detail": errors}, status_code=422)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.websocket("/ws/events")
async def ws_events(ws: WebSocket) -> None:
    # browsers do not apply CORS to WebSockets: without this any web page could read the feed
    if ws.headers.get("origin") not in settings.cors_origin_list:
        await ws.close(code=1008)
        return
    await broadcaster.connect(ws)
    try:
        while True:
            if len(await ws.receive_text()) > MAX_WS_MESSAGE:  # keep-alive only
                await ws.close(code=1009)
                broadcaster.disconnect(ws)
                return
    except WebSocketDisconnect:
        broadcaster.disconnect(ws)
