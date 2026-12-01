"""Подписка на RabbitMQ (aio-pika) и маршрутизация событий в WebSocket."""
import asyncio
import json
import logging

import aio_pika

from .formatter import build_message, get_user_id
from .manager import ConnectionManager

log = logging.getLogger("notification.consumer")

from src.config import NOTIFICATION_QUEUE, RABBITMQ_EXCHANGE, RABBITMQ_URL

# Контракт: topic-exchange, durable (так объявляет publisher), routing key = type события.
EXCHANGE_NAME = RABBITMQ_EXCHANGE
EXCHANGE_TYPE = aio_pika.ExchangeType.TOPIC
QUEUE_NAME = NOTIFICATION_QUEUE
BINDING_KEY = "#"  # все типы событий
RETRY_DELAY = 5


class NotificationConsumer:
    def __init__(self, manager: ConnectionManager) -> None:
        self._manager = manager
        self._connection: aio_pika.abc.AbstractRobustConnection | None = None

    async def run(self) -> None:
        """Подключается (с повторами при старте) и потребляет сообщения до отмены."""
        while True:
            try:
                # connect_robust сам переподключается и восстанавливает
                # канал/очередь/consumer при обрыве уже после первого коннекта.
                self._connection = await aio_pika.connect_robust(RABBITMQ_URL)
                break
            except Exception as exc:
                log.warning("RabbitMQ недоступен (%s), повтор через %ss", exc, RETRY_DELAY)
                await asyncio.sleep(RETRY_DELAY)

        channel = await self._connection.channel()
        await channel.set_qos(prefetch_count=10)
        exchange = await channel.declare_exchange(
            EXCHANGE_NAME, EXCHANGE_TYPE, durable=True
        )
        queue = await channel.declare_queue(QUEUE_NAME, durable=True)
        await queue.bind(exchange, routing_key=BINDING_KEY)
        log.info("consuming %s <- %s", QUEUE_NAME, EXCHANGE_NAME)
        await queue.consume(self._on_message)

        try:
            await asyncio.Future()  # ждём отмены задачи
        finally:
            await self.close()

    async def _on_message(self, message: aio_pika.abc.AbstractIncomingMessage) -> None:
        # ACK после успешной обработки; при исключении — reject без requeue,
        # чтобы «битое» сообщение не зацикливалось.
        async with message.process(requeue=False, ignore_processed=True):
            try:
                event = json.loads(message.body.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                log.error("невалидный JSON, сообщение отброшено")
                return
            user_id = get_user_id(event)
            if user_id is None:
                log.warning("событие без user_id, пропущено")
                return
            delivered = await self._manager.send_to_user(user_id, build_message(event))
            log.info("event=%s user=%s delivered=%d", event.get("type"), user_id, delivered)

    async def close(self) -> None:
        if self._connection and not self._connection.is_closed:
            await self._connection.close()