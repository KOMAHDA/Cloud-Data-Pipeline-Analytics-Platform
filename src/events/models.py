from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


class EventType(str, Enum):
    """Типы значимых событий предметной области."""

    JOB_CREATED = "job.created"
    JOB_RUNNING = "job.running"
    JOB_COMPLETED = "job.completed"
    JOB_FAILED = "job.failed"
    JOB_PENDING = "job.pending"
    DATASET_UPLOADED = "dataset.uploaded"
    PIPELINE_PUBLISHED = "pipeline.published"


class NotificationEvent(BaseModel):
    """Единый конверт события для RabbitMQ."""

    event_id: str = Field(default_factory=lambda: uuid4().hex)
    version: int = 1
    type: EventType
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    user_id: int
    data: dict[str, Any] = Field(default_factory=dict)
