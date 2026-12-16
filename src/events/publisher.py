import logging
import threading
import time
from typing import Any

import pika

from src.config import EVENT_SERIALIZER, RABBITMQ_EXCHANGE, RABBITMQ_URL
from src.events.models import EventType, NotificationEvent
from src.events.serialization import normalize_format, serialize_event

logger = logging.getLogger("events.publisher")


class EventPublisher:
    def __init__(
        self,
        url: str = RABBITMQ_URL,
        exchange: str = RABBITMQ_EXCHANGE,
        serializer: str = EVENT_SERIALIZER,
    ) -> None:
        self._url = url
        self._exchange = exchange
        self._serializer = normalize_format(serializer)
        self._lock = threading.Lock()
        self._connection: Any = None
        self._channel: Any = None
        self._retry_after = 0.0

    def _connect(self) -> None:
        parameters = pika.URLParameters(self._url)
        parameters.socket_timeout = 1.5
        parameters.connection_attempts = 1
        parameters.blocked_connection_timeout = 2
        self._connection = pika.BlockingConnection(parameters)
        self._channel = self._connection.channel()
        self._channel.exchange_declare(
            exchange=self._exchange,
            exchange_type="topic",
            durable=True,
        )

    def _close(self) -> None:
        try:
            if self._connection is not None and self._connection.is_open:
                self._connection.close()
        except Exception:
            logger.debug("Failed to close RabbitMQ connection", exc_info=True)
        finally:
            self._connection = None
            self._channel = None

    def publish(self, event: NotificationEvent) -> bool:
        try:
            body, content_type = serialize_event(event, self._serializer)
        except Exception as exc:
            logger.warning(
                "[RabbitMQ] serialization failed event=%s: %r",
                event.type.value,
                exc,
            )
            return False

        with self._lock:
            if time.monotonic() < self._retry_after:
                logger.debug(
                    "[RabbitMQ] broker is cooling down, event=%s skipped",
                    event.type.value,
                )
                return False

            try:
                if (
                    self._connection is None
                    or self._channel is None
                    or not self._connection.is_open
                    or not self._channel.is_open
                ):
                    self._connect()

                self._channel.basic_publish(
                    exchange=self._exchange,
                    routing_key=event.type.value,
                    body=body,
                    properties=pika.BasicProperties(
                        content_type=content_type,
                        delivery_mode=2,
                    ),
                )
                self._retry_after = 0.0
                logger.info(
                    "[RabbitMQ] published event=%s event_id=%s user_id=%s serializer=%s",
                    event.type.value,
                    event.event_id,
                    event.user_id,
                    self._serializer,
                )
                return True
            except Exception as exc:
                self._retry_after = time.monotonic() + 5.0
                logger.warning(
                    "[RabbitMQ] publish failed event=%s: %r",
                    event.type.value,
                    exc,
                )
                self._close()
                return False


event_publisher = EventPublisher()


def publish_event(event_type: EventType, user_id: int, **data: Any) -> bool:
    return event_publisher.publish(
        NotificationEvent(type=event_type, user_id=user_id, data=data)
    )


def publish_job_event(event_type: EventType, job: Any, **extra: Any) -> bool:
    if job is None:
        logger.warning("[RabbitMQ] job event=%s skipped: job is None", event_type.value)
        return False

    data = {
        "job_id": job.id,
        "dataset_id": job.dataset_id,
        "pipeline_id": job.pipeline_id,
        "status": job.status,
        "current_step": job.current_step,
    }
    data.update(extra)
    return publish_event(event_type, job.user_id, **data)
