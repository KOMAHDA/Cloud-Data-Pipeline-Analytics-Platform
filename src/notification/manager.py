import asyncio
import logging
from collections import defaultdict

from websockets.asyncio.server import ServerConnection

from src.events.serialization import PICKLE_FORMAT, serialize_ws_message

log = logging.getLogger("notification.manager")


class ConnectionManager:
    def __init__(self) -> None:
        self._connections: dict[str, set[ServerConnection]] = defaultdict(set)
        self._formats: dict[ServerConnection, str] = {}
        self._lock = asyncio.Lock()

    async def connect(
        self,
        user_id: str,
        ws: ServerConnection,
        message_format: str = "json",
    ) -> None:
        async with self._lock:
            self._connections[user_id].add(ws)
            self._formats[ws] = message_format
        log.info(
            "user=%s connected (tabs=%d, format=%s)",
            user_id,
            len(self._connections[user_id]),
            message_format,
        )

    async def disconnect(self, user_id: str, ws: ServerConnection) -> None:
        async with self._lock:
            conns = self._connections.get(user_id)
            if conns:
                conns.discard(ws)
                if not conns:
                    del self._connections[user_id]
            self._formats.pop(ws, None)
        log.info("user=%s disconnected", user_id)

    async def send_to_socket(
        self,
        ws: ServerConnection,
        message: dict,
        message_format: str = "json",
    ) -> None:
        payload = serialize_ws_message(message, message_format)
        await ws.send(payload)

    async def send_to_user(self, user_id: str, message: dict) -> int:
        async with self._lock:
            targets = [
                (ws, self._formats.get(ws, "json"))
                for ws in self._connections.get(user_id, ())
            ]

        delivered = 0
        for ws, message_format in targets:
            try:
                await self.send_to_socket(ws, message, message_format)
                delivered += 1
            except Exception:
                log.warning(
                    "send failed, dropping socket user=%s format=%s",
                    user_id,
                    message_format,
                )
                await self.disconnect(user_id, ws)
        return delivered


manager = ConnectionManager()
