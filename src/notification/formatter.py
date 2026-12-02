from datetime import datetime, timezone
from typing import Any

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
    uid = event.get("user_id")
    return None if uid is None else str(uid)


def _first(data: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        value = data.get(key)
        if value not in (None, ""):
            return value
    return None


def _details(event_type: str, data: dict[str, Any]) -> list[str]:
    parts: list[str] = []
    job_id = data.get("job_id")

    if event_type.startswith("job."):
        if job_id is not None:
            parts.append(f"#{job_id}")

        if event_type == "job.created":
            dataset_name = _first(data, "dataset_name", "name")
            pipeline_title = _first(data, "pipeline_title", "name")
            if dataset_name:
                parts.append(f"датасет «{dataset_name}»")
            if pipeline_title:
                parts.append(f"пайплайн «{pipeline_title}»")
        elif event_type == "job.completed":
            completed_steps = _first(data, "completed_steps", "current_step")
            if completed_steps is not None:
                parts.append(f"шагов: {completed_steps}")
            final_rows = data.get("final_rows")
            if final_rows is not None:
                parts.append(f"строк на выходе: {final_rows}")
        elif event_type == "job.failed":
            error = _first(data, "error_message", "error", "message", "reason")
            if error:
                parts.append(str(error))
        elif event_type == "job.pending":
            reason = _first(data, "reason", "error_message", "message")
            if reason:
                parts.append(str(reason))
    elif event_type == "dataset.uploaded":
        name = _first(data, "dataset_name", "name", "filename")
        if name:
            parts.append(str(name))
        else:
            dataset_id = data.get("dataset_id")
            if dataset_id is not None:
                parts.append(f"#{dataset_id}")
        row_count = data.get("row_count")
        if row_count is not None:
            parts.append(f"строк: {row_count}")
    elif event_type == "pipeline.published":
        title = _first(data, "pipeline_title", "name")
        if title:
            parts.append(str(title))
        else:
            pipeline_id = data.get("pipeline_id")
            if pipeline_id is not None:
                parts.append(f"#{pipeline_id}")

    return parts


def format_event(event: dict[str, Any]) -> str:
    event_type = get_event_type(event)
    title = TITLES.get(event_type, f"Событие {event_type}")
    details = _details(event_type, event.get("data") or {})
    return f"{title}: {', '.join(details)}" if details else title


def build_notification(event: dict[str, Any]) -> dict[str, Any]:
    """Уведомление в формате контракта (внутренний объект)."""
    data = event.get("data") or {}
    ts = event.get("occurred_at") or datetime.now(timezone.utc).isoformat()
    return {
        "id": str(event.get("event_id", "")),
        "event_type": get_event_type(event),
        "message": format_event(event),
        "created_at": str(ts),
        "job_id": data.get("job_id"),
        "data": data,
    }


def build_message(event: dict[str, Any]) -> dict[str, Any]:
    """Сообщение, которое уходит в WebSocket (конверт контракта)."""
    return {"type": "notification", "notification": build_notification(event)}
