from src.events.models import EventType, NotificationEvent
from src.events.serialization import (
    JSON_CONTENT_TYPE,
    JSON_FORMAT,
    PICKLE_CONTENT_TYPE,
    PICKLE_FORMAT,
    deserialize_event,
    deserialize_ws_message,
    normalize_format,
    serialize_event,
    serialize_ws_message,
)

__all__ = [
    "EventType",
    "NotificationEvent",
    "event_publisher",
    "publish_event",
    "publish_job_event",
    "JSON_CONTENT_TYPE",
    "JSON_FORMAT",
    "PICKLE_CONTENT_TYPE",
    "PICKLE_FORMAT",
    "deserialize_event",
    "deserialize_ws_message",
    "normalize_format",
    "serialize_event",
    "serialize_ws_message",
]


def __getattr__(name: str):
    """Ленивый импорт publisher: notification-образу не нужен pika."""
    if name in {"event_publisher", "publish_event", "publish_job_event"}:
        from src.events import publisher

        return getattr(publisher, name)
    raise AttributeError(name)
