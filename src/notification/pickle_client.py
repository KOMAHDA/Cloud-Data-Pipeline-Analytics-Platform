"""Консольный WebSocket-клиент с pickle-сериализацией.

Пример:
    python -m src.notification.pickle_client <JWT>
    python -m src.notification.pickle_client <JWT> --url ws://127.0.0.1:8001/ws
"""
import argparse
import asyncio
import json

from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed

from src.events.serialization import deserialize_ws_message


async def run(token: str, base_url: str) -> None:
    async with connect(base_url) as ws:
        await ws.send(
            json.dumps(
                {
                    "type": "auth",
                    "token": token,
                    "format": "pickle",
                }
            )
        )
        print(f"connected: {base_url}")
        try:
            async for raw in ws:
                message = deserialize_ws_message(raw, "pickle")
                print(json.dumps(message, ensure_ascii=False, indent=2))
        except ConnectionClosed as exc:
            print(f"closed: code={exc.code}, reason={exc.reason}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Pickle WebSocket client")
    parser.add_argument("token", help="JWT access token")
    parser.add_argument(
        "--url",
        default="ws://127.0.0.1:8001/ws",
        help="WebSocket endpoint",
    )
    args = parser.parse_args()
    asyncio.run(run(args.token, args.url))


if __name__ == "__main__":
    main()
