import asyncio
import json
import logging
from fastapi import WebSocket

logger = logging.getLogger(__name__)


class ConnectionManager:
    def __init__(self) -> None:
        self._active: set[WebSocket] = set()
        self._lock = asyncio.Lock()

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        async with self._lock: ## to prevent race condition and make the connection of new memeber parallel with calculations
            self._active.add(ws)
        logger.info("WS client connected – total=%d", len(self._active))

    async def disconnect(self, ws: WebSocket) -> None:
        async with self._lock:
            self._active.discard(ws)
        logger.info("WS client disconnected – total=%d", len(self._active))

    async def broadcast(self, data: dict) -> None:
        """
        Send a JSON snapshot to every connected client.
        Silently removes clients that have closed their connection.
        """
        if not self._active:
            return

        message = json.dumps(data)
        dead: list[WebSocket] = []

        async with self._lock:
            targets = list(self._active)

        for ws in targets:
            try:
                await ws.send_text(message)
            except Exception as exc:
                logger.debug("WS send failed (client likely disconnected): %s", exc)
                dead.append(ws)

        if dead:
            async with self._lock:
                for ws in dead:
                    self._active.discard(ws)

    @property
    def connection_count(self) -> int:
        return len(self._active)

manager = ConnectionManager()
