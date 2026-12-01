"""Notification Service: FastAPI + WebSocket.

Запуск (строго один воркер — подключения хранятся в памяти процесса):
    python -m src.notification.main
или:
    uvicorn src.notification.main:app --port 8001 --workers 1
"""
import asyncio
import contextlib
import logging
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, status
from fastapi.responses import FileResponse

from src.api.security import decode_access_token
from src.config import NOTIFICATION_HOST, NOTIFICATION_PORT

from .consumer import NotificationConsumer
from .manager import manager

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("notification")

STATIC_DIR = Path(__file__).parent / "static"


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    consumer = NotificationConsumer(manager)
    task = asyncio.create_task(consumer.run(), name="rabbit-consumer")
    try:
        yield
    finally:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task


app = FastAPI(title="Notification Service", lifespan=lifespan)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


def _user_id_from_token(token: str | None) -> str | None:
    """Возвращает user_id из JWT или None, если токен невалиден."""
    if not token:
        return None
    try:
        claims = decode_access_token(token)
    except Exception:
        return None
    uid = claims.get("sub")  # create_access_token кладёт id в "sub" как строку
    return None if uid is None else str(uid)


@app.websocket("/ws")
async def ws_endpoint(websocket: WebSocket, token: str | None = None) -> None:
    user_id = _user_id_from_token(token)
    if user_id is None:
        # Сначала accept, иначе клиент увидит HTTP 403 вместо кода 1008.
        await websocket.accept()
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await websocket.accept()
    await manager.connect(user_id, websocket)
    try:
        while True:
            await websocket.receive_text()  # держим соединение; ping от клиента игнорируем
    except WebSocketDisconnect:
        pass
    finally:
        await manager.disconnect(user_id, websocket)


if __name__ == "__main__":
    import uvicorn

    # Один процесс: подключения живут в памяти (аналог --workers 1).
    uvicorn.run(app, host=NOTIFICATION_HOST, port=NOTIFICATION_PORT)