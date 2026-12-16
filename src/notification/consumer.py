import asyncio
import logging

import aio_pika

from src.config import (
    EVENT_SERIALIZER,
    NOTIFICATION_PREFETCH,
    NOTIFICATION_PROCESS_DELAY,
    NOTIFICATION_QUEUE,
    NOTIFICATION_REQUEUE_DEMO,
    NOTIFICATION_REQUEUE_EVENT,
    RABBITMQ_EXCHANGE,
    RABBITMQ_URL,
)
from src.events.serialization import deserialize_event
from src.notification.formatter import build_message, get_user_id
from src.notification.manager import ConnectionManager

log = logging.getLogger("notification.consumer")

EXCHANGE_NAME = RABBITMQ_EXCHANGE
EXCHANGE_TYPE = aio_pika.ExchangeType.TOPIC
QUEUE_NAME = NOTIFICATION_QUEUE
BINDING_KEY = "#"
RETRY_DELAY = 5


class NotificationConsumer:
    def __init__(self, manager: ConnectionManager) -> None:
        self._manager = manager
        self._connection: aio_pika.abc.AbstractRobustConnection | None = None
        self._stopping = False
        self.connected = False

    async def run(self) -> None:

        while not self._stopping:
            try:
                await self._consume()
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                self.connected = False
                log.warning(
                    "RabbitMQ consumer error (%s), retry in %ss",
                    exc,
                    RETRY_DELAY,
                )
                await asyncio.sleep(RETRY_DELAY)
        self.connected = False

    async def _consume(self) -> None:
        connection = await aio_pika.connect_robust(RABBITMQ_URL)
        self._connection = connection
        try:
            channel = await connection.channel()
            await channel.set_qos(prefetch_count=NOTIFICATION_PREFETCH)
            exchange = await channel.declare_exchange(
                EXCHANGE_NAME,
                EXCHANGE_TYPE,
                durable=True,
            )
            queue = await channel.declare_queue(QUEUE_NAME, durable=True)
            await queue.bind(exchange, routing_key=BINDING_KEY)
            await queue.consume(self._on_message)
            self.connected = True
            log.info(
                "consuming %s <- %s (serializer=%s)",
                QUEUE_NAME,
                EXCHANGE_NAME,
                EVENT_SERIALIZER,
            )
            await asyncio.Future()
        finally:
            self.connected = False
            self._connection = None
            if not connection.is_closed:
                await connection.close()

    async def _on_message(self, message: aio_pika.abc.AbstractIncomingMessage) -> None:
        try:
            event = deserialize_event(
                message.body,
                content_type=message.content_type,
                default_format=EVENT_SERIALIZER,
            )
        except Exception as exc:
            log.error("invalid event dropped: %s", exc)
            await message.ack()
            return

        event_dict = event.model_dump(mode="json")
        user_id = get_user_id(event_dict)
        if user_id is None:
            log.warning("event without user_id skipped")
            await message.ack()
            return

        event_type = event_dict.get("type")
        event_id = event_dict.get("event_id")

        if (
            NOTIFICATION_REQUEUE_DEMO
            and event_type == NOTIFICATION_REQUEUE_EVENT
            and not message.redelivered
        ):
            log.warning(
                "REQUEUE demo: event=%s event_id=%s delivery_tag=%s redelivered=%s",
                event_type,
                event_id,
                message.delivery_tag,
                message.redelivered,
            )
            await message.nack(requeue=True)
            return

        try:
            delivered = await self._manager.send_to_user(
                user_id,
                build_message(event_dict),
            )
            log.info(
                "event=%s event_id=%s user=%s delivered=%d redelivered=%s",
                event_type,
                event_id,
                user_id,
                delivered,
                message.redelivered,
            )

            if NOTIFICATION_PROCESS_DELAY > 0:
                log.info(
                    "ACK delay %.2fs: event=%s event_id=%s delivery_tag=%s",
                    NOTIFICATION_PROCESS_DELAY,
                    event_type,
                    event_id,
                    message.delivery_tag,
                )
                await asyncio.sleep(NOTIFICATION_PROCESS_DELAY)

            await message.ack()
        except Exception as exc:
            log.exception("message handling failed: %s", exc)
            try:
                await message.nack(requeue=False)
            except Exception:
                log.exception("nack failed")

    async def close(self) -> None:
        self._stopping = True
        if self._connection is not None and not self._connection.is_closed:
            await self._connection.close()
