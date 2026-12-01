"""Активные WebSocket-подключения, сгруппированные по user_id."""
import asyncio
import logging
from collections import defaultdict

from fastapi import WebSocket

log = logging.getLogger("notification.manager")


class ConnectionManager:
    def __init__(self) -> None:
        self._connections: dict[str, set[WebSocket]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def connect(self, user_id: str, ws: WebSocket) -> None:
        async with self._lock:
            self._connections[user_id].add(ws)
        log.info("user=%s connected (tabs=%d)", user_id, len(self._connections[user_id]))

    async def disconnect(self, user_id: str, ws: WebSocket) -> None:
        async with self._lock:
            conns = self._connections.get(user_id)
            if conns:
                conns.discard(ws)
                if not conns:
                    del self._connections[user_id]
        log.info("user=%s disconnected", user_id)

    async def send_to_user(self, user_id: str, message: dict) -> int:
        """Отправляет сообщение во все вкладки пользователя. Возвращает число доставок."""
        async with self._lock:
            targets = list(self._connections.get(user_id, ()))
        delivered = 0
        for ws in targets:
            try:
                await ws.send_json(message)
                delivered += 1
            except Exception:
                log.warning("send failed, dropping socket user=%s", user_id)
                await self.disconnect(user_id, ws)
        return delivered


manager = ConnectionManager()