import asyncio
import contextlib
import json
import logging
from pathlib import Path
from urllib.parse import urlparse

from websockets.asyncio.server import ServerConnection, serve
from websockets.datastructures import Headers
from websockets.exceptions import ConnectionClosed
from websockets.http11 import Response

from src.api.security import decode_access_token
from src.config import NOTIFICATION_HOST, NOTIFICATION_PORT
from src.notification.consumer import NotificationConsumer
from src.notification.manager import manager

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("notification")

ALLOWED_FORMATS = {"json", "pickle"}
STATIC_DIR = Path(__file__).parent / "static"

consumer = NotificationConsumer(manager)


def _identity_from_token(token: str | None) -> tuple[str, str] | None:
    if not token:
        return None
    try:
        claims = decode_access_token(token)
    except Exception:
        return None
    uid = claims.get("sub")
    if uid is None:
        return None
    return str(uid), str(claims.get("role", ""))


def _http_response(status: int, reason: str, content_type: str, body: bytes) -> Response:
    return Response(
        status,
        reason,
        Headers(
            [
                ("Content-Type", content_type),
                ("Content-Length", str(len(body))),
            ]
        ),
        body,
    )


async def _process_request(_connection: ServerConnection, request) -> Response | None:
    path = urlparse(request.path).path

    if path == "/health":
        body = json.dumps(
            {"status": "ok", "broker_connected": consumer.connected}
        ).encode("utf-8")
        return _http_response(200, "OK", "application/json", body)

    if path in ("/", "/index.html"):
        body = (STATIC_DIR / "index.html").read_bytes()
        return _http_response(200, "OK", "text/html; charset=utf-8", body)

    if path != "/ws":
        return _http_response(404, "Not Found", "text/plain", b"Not Found")

    return None


async def _handler(websocket: ServerConnection) -> None:
    try:
        raw = await asyncio.wait_for(websocket.recv(), timeout=10)
    except (asyncio.TimeoutError, ConnectionClosed):
        await websocket.close(code=1008, reason="auth timeout")
        return

    try:
        auth = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        await websocket.close(code=1008, reason="auth required")
        return

    if not isinstance(auth, dict) or auth.get("type") != "auth":
        await websocket.close(code=1008, reason="auth required")
        return

    token = auth.get("token")
    message_format = str(auth.get("format", "json")).strip().lower()

    identity = _identity_from_token(token)
    if identity is None or message_format not in ALLOWED_FORMATS:
        await websocket.close(code=1008, reason="invalid token or format")
        return

    user_id, role = identity
    await manager.connect(user_id, websocket, message_format)
    await manager.send_to_socket(
        websocket,
        {"type": "connected", "user_id": int(user_id), "role": role},
        message_format,
    )

    try:
        async for message in websocket:
            if message == "ping":
                await manager.send_to_socket(
                    websocket,
                    {"type": "pong"},
                    message_format,
                )
    except ConnectionClosed:
        pass
    finally:
        await manager.disconnect(user_id, websocket)


async def main() -> None:
    consumer_task = asyncio.create_task(consumer.run(), name="rabbit-consumer")
    server = await serve(
        _handler,
        NOTIFICATION_HOST,
        NOTIFICATION_PORT,
        process_request=_process_request,
        ping_interval=20,
        ping_timeout=20,
    )
    log.info(
        "WebSocket server started on ws://%s:%s/ws",
        NOTIFICATION_HOST,
            NOTIFICATION_PORT,
    )
    try:
        await asyncio.Future()
    finally:
        server.close()
        await server.wait_closed()
        consumer_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await consumer_task
        await consumer.close()


if __name__ == "__main__":
    asyncio.run(main())
