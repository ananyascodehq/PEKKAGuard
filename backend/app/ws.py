"""WebSocket broadcaster for /ws/events."""
import asyncio
from typing import Any

from fastapi import WebSocket


class Broadcaster:
    def __init__(self) -> None:
        self._clients: set[WebSocket] = set()

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self._clients.add(ws)

    def disconnect(self, ws: WebSocket) -> None:
        self._clients.discard(ws)

    async def broadcast(self, type_: str, data: Any) -> None:
        """Send {"type": ..., "data": ...} to every client; drop dead sockets."""
        if hasattr(data, "model_dump"):
            data = data.model_dump(mode="json")
        message = {"type": type_, "data": data}
        results = await asyncio.gather(
            *(c.send_json(message) for c in list(self._clients)),
            return_exceptions=True,
        )
        for client, res in zip(list(self._clients), results):
            if isinstance(res, Exception):
                self._clients.discard(client)


broadcaster = Broadcaster()
