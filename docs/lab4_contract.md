# ЛР4 — контракт между API Service и Notification Service

Документ фиксирует формат взаимодействия между частью A (API → RabbitMQ)
и частью B (RabbitMQ → Notification Service → WebSocket).

## 1. Брокер

| Параметр | Значение |
|---|---|
| URL | `amqp://guest:guest@localhost:5672/` |
| Exchange | `pipeline.events` |
| Тип exchange | `topic`, `durable=True` |
| Очередь | `notifications`, `durable=True` |
| Binding | `#` |
| Routing key | равен типу события |

## 2. Переменные окружения

```env
RABBITMQ_URL=amqp://guest:guest@localhost:5672/
RABBITMQ_EXCHANGE=pipeline.events
NOTIFICATION_QUEUE=notifications
NOTIFICATION_HOST=0.0.0.0
NOTIFICATION_PORT=8001
```

`JWT_SECRET_KEY` должен быть одинаковым у API Service и Notification Service.

## 3. Формат события

```json
{
  "event_id": "9257344f0f9847fe841ad167097ce405",
  "version": 1,
  "type": "job.completed",
  "occurred_at": "2026-12-01T12:00:00+00:00",
  "user_id": 15,
  "data": {
    "job_id": 4,
    "dataset_id": 3,
    "pipeline_id": 3,
    "status": "COMPLETED",
    "current_step": 2,
    "completed_steps": 2,
    "final_rows": 2
  }
}
```

Общие поля:

- `event_id` — уникальный идентификатор события;
- `version` — версия контракта, сейчас `1`;
- `type` — тип события;
- `occurred_at` — время события в UTC;
- `user_id` — получатель уведомления;
- `data` — полезная нагрузка, зависит от типа события.

## 4. Типы событий

| Тип | Когда публикуется | Поля `data` |
|---|---|---|
| `job.created` | после `POST /jobs` | `job_id`, `dataset_id`, `pipeline_id`, `status`, `current_step`, `dataset_name`, `pipeline_title` |
| `job.running` | после перевода задачи в `RUNNING` | `job_id`, `dataset_id`, `pipeline_id`, `status`, `current_step` |
| `job.completed` | после успешного завершения | `job_id`, `dataset_id`, `pipeline_id`, `status`, `current_step`, `completed_steps`, `final_rows` |
| `job.failed` | после ошибки выполнения | `job_id`, `dataset_id`, `pipeline_id`, `status`, `current_step`, `error_message` |
| `job.pending` | если gRPC недоступен и задача вернулась в `PENDING` | `job_id`, `dataset_id`, `pipeline_id`, `status`, `current_step`, `reason` |
| `dataset.uploaded` | после загрузки датасета | `dataset_id`, `dataset_name`, `row_count`, `file_size_bytes` |
| `pipeline.published` | после публикации пайплайна | `pipeline_id`, `pipeline_title` |

## 5. WebSocket-контракт

- URL: `ws://localhost:8001/ws?token=<JWT>`
- Невалидный или отсутствующий токен: сервер принимает соединение и закрывает его с кодом `1008`.
- При успешном подключении сервер отправляет:

```json
{"type": "connected", "user_id": 15, "role": "CLIENT"}
```

- Уведомление:

```json
{
  "type": "notification",
  "notification": {
    "id": "9257344f0f9847fe841ad167097ce405",
    "event_type": "job.completed",
    "message": "Задача #4 успешно завершена (шагов: 2, строк на выходе: 2)",
    "created_at": "2026-12-01T12:00:00+00:00",
    "job_id": 4,
    "data": {}
  }
}
```

## 6. Разделение ответственности

### Исполнитель A

- `src/events/*`
- `src/config.py`
- `requirements(lab4).txt`
- `src/api/routers/jobs.py`
- `src/api/routers/admin.py`
- `src/api/routers/datasets.py` (опционально)
- `src/api/routers/pipelines.py` (опционально)
- этот документ

### Исполнитель B

- `src/notification/*`
- `src/notification/static/index.html`

Исполнитель B не меняет `src/api/*`, `src/events/*`, `src/config.py` и
`requirements(lab4).txt`. Исполнитель A не меняет `src/notification/*`.

## 7. Проверка части A без Notification Service

1. Запустить RabbitMQ.
2. Запустить API и gRPC.
3. Выполнить сценарий с задачей.
4. Открыть RabbitMQ Management UI (`http://localhost:15672`, `guest/guest`)
   и посмотреть exchange `pipeline.events` / очередь `notifications`.
5. В логах API должны быть строки `[RabbitMQ] published event=...`.

Проверить, что при остановленном RabbitMQ API продолжает обрабатывать запросы,
а в логах появляется предупреждение о неудачной публикации.
