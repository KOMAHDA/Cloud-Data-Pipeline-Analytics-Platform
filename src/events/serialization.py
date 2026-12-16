import json
import logging
import pickle
from typing import Any

from src.events.models import NotificationEvent

logger = logging.getLogger("events.serialization")

JSON_FORMAT = "json"
PICKLE_FORMAT = "pickle"
JSON_CONTENT_TYPE = "application/json"
PICKLE_CONTENT_TYPE = "application/python-pickle"

_ALLOWED_FORMATS = {JSON_FORMAT, PICKLE_FORMAT}


def normalize_format(value: str | None) -> str:
    fmt = (value or JSON_FORMAT).strip().lower()
    if fmt not in _ALLOWED_FORMATS:
        logger.warning("Unknown serializer %r, falling back to json", value)
        return JSON_FORMAT
    return fmt


def serialize_event(event: NotificationEvent, fmt: str) -> tuple[bytes, str]:
    fmt = normalize_format(fmt)
    if fmt == PICKLE_FORMAT:
        payload = pickle.dumps(event.model_dump(), protocol=pickle.HIGHEST_PROTOCOL)
        return payload, PICKLE_CONTENT_TYPE
    payload = event.model_dump_json().encode("utf-8")
    return payload, JSON_CONTENT_TYPE


def deserialize_event(
    body: bytes,
    content_type: str | None = None,
    default_format: str = JSON_FORMAT,
) -> NotificationEvent:
    if content_type == PICKLE_CONTENT_TYPE:
        fmt = PICKLE_FORMAT
    elif content_type == JSON_CONTENT_TYPE:
        fmt = JSON_FORMAT
    else:
        fmt = normalize_format(default_format)

    if fmt == PICKLE_FORMAT:
        data = pickle.loads(body)
        if not isinstance(data, dict):
            raise ValueError("Pickle payload must be a mapping")
        return NotificationEvent.model_validate(data)
    return NotificationEvent.model_validate_json(body)


def serialize_ws_message(message: dict[str, Any], fmt: str) -> str | bytes:
    fmt = normalize_format(fmt)
    if fmt == PICKLE_FORMAT:
        return pickle.dumps(message, protocol=pickle.HIGHEST_PROTOCOL)
    return json.dumps(message, ensure_ascii=False)


def deserialize_ws_message(data: str | bytes, fmt: str) -> dict[str, Any]:
    fmt = normalize_format(fmt)
    if fmt == PICKLE_FORMAT:
        value = pickle.loads(data)
    else:
        value = json.loads(data)
    if not isinstance(value, dict):
        raise ValueError("WebSocket payload must be a mapping")
    return value
