import argparse
import asyncio
import json
from urllib.parse import quote

from websockets.asyncio.client import connect

from src.events.serialization import deserialize_ws_message


async def run(token: str, base_url: str) -> None:
    url = f"{base_url}?token={quote(token)}&format=pickle"
    async with connect(url) as ws:
        print(f"connected: {url.split('?')[0]}")
        async for raw in ws:
            message = deserialize_ws_message(raw, "pickle")
            print(json.dumps(message, ensure_ascii=False, indent=2))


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
