"""Преобразование события (NotificationEvent из src/events/models.py) в текст."""
from datetime import datetime, timezone
from typing import Any

# Типы событий — строго из EventType контракта.
TITLES: dict[str, str] = {
    "job.created": "Задача создана",
    "job.pending": "Задача ожидает запуска",
    "job.running": "Задача выполняется",
    "job.completed": "Задача завершена",
    "job.failed": "Задача завершилась с ошибкой",
    "dataset.uploaded": "Датасет загружен",
    "pipeline.published": "Пайплайн опубликован",
}


def get_event_type(event: dict[str, Any]) -> str:
    return str(event.get("type") or "unknown")


def get_user_id(event: dict[str, Any]) -> str | None:
    """Владелец события. В контракте user_id — int; в JWT sub — строка,
    поэтому везде сравниваем как строки."""
    uid = event.get("user_id")
    return None if uid is None else str(uid)


def _details(event_type: str, data: dict[str, Any]) -> list[str]:
    parts: list[str] = []
    if event_type.startswith("job."):
        if data.get("job_id") is not None:
            parts.append(f"#{data['job_id']}")
        if data.get("current_step"):
            parts.append(f"шаг: {data['current_step']}")
    elif event_type == "dataset.uploaded":
        label = data.get("name") or data.get("filename") or data.get("dataset_id")
        if label is not None:
            parts.append(str(label))
    elif event_type == "pipeline.published":
        label = data.get("name") or data.get("pipeline_id")
        if label is not None:
            parts.append(str(label))
    # Причина ошибки, если API её передал в extra.
    for key in ("error", "message", "reason"):
        if data.get(key):
            parts.append(str(data[key]))
            break
    return parts


def format_event(event: dict[str, Any]) -> str:
    event_type = get_event_type(event)
    title = TITLES.get(event_type, f"Событие {event_type}")
    details = _details(event_type, event.get("data") or {})
    return f"{title}: {', '.join(details)}" if details else title


def build_message(event: dict[str, Any]) -> dict[str, str]:
    """Сообщение, которое уходит в WebSocket."""
    ts = event.get("occurred_at") or datetime.now(timezone.utc).isoformat()
    return {
        "event_id": str(event.get("event_id", "")),
        "type": get_event_type(event),
        "text": format_event(event),
        "time": str(ts),
    }