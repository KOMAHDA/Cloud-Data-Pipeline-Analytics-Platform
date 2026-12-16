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
EVENT_SERIALIZER=json
```

`JWT_SECRET_KEY` должен быть одинаковым у API Service и Notification Service.
`EVENT_SERIALIZER` принимает `json` или `pickle`; по умолчанию `json`.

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

### Сериализация

Поддерживаются два формата:

| Формат | `content_type` | Где используется |
|---|---|---|
| JSON | `application/json` | по умолчанию, удобно смотреть в RabbitMQ UI |
| pickle | `application/python-pickle` | демонстрация бинарной сериализации |

Переключение для RabbitMQ:

```env
EVENT_SERIALIZER=pickle
```

Consumer определяет формат по `content_type` сообщения и при отсутствии
заголовка использует `EVENT_SERIALIZER`.

Важно: `pickle.loads` нельзя применять к данным из недоверенного источника.
В учебном проекте брокер считается доверенным внутренним компонентом.
Для внешних сообщений используйте JSON.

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

- URL: `ws://localhost:8001/ws`
- После установки соединения клиент первым сообщением отправляет авторизацию:

```json
{"type": "auth", "token": "<JWT>", "format": "json"}
```

- `format` принимает `json` (по умолчанию) или `pickle`.
- В режиме `pickle` сервер отправляет бинарные кадры с `pickle`-сериализованным словарём.
- На первое auth-сообщение даётся 10 секунд; иначе сервер закрывает соединение с кодом `1008`.
- Невалидный или отсутствующий токен: сервер закрывает соединение с кодом `1008`.
- Сервер не регистрирует соединение до успешной проверки JWT.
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

### WebSocket в режиме pickle

Подключение идёт на тот же URL `ws://localhost:8001/ws`, но первым
auth-сообщением передаётся `format: "pickle"`:

```json
{"type": "auth", "token": "<JWT>", "format": "pickle"}
```

Формат сообщений тот же, что и в JSON-режиме, но кадр бинарный и содержит
результат `pickle.dumps(dict)`. Для демонстрации есть консольный клиент:

```powershell
.\.venv\Scripts\python.exe -m src.notification.pickle_client <JWT>
```

## 8. Запуск

API Service запускается через uvicorn, как в ЛР1–3. Notification Service —
отдельный WebSocket-сервер на библиотеке `websockets`, без uvicorn и без
ASGI-фреймворка.

```powershell
# API Service
.\.venv\Scripts\uvicorn.exe src.api.main:app --port 8000

# Notification Service — чистые WebSocket-методы
.\.venv\Scripts\python.exe -m src.notification.main

# gRPC Service
.\.venv\Scripts\python.exe -m src.grpc_service.server
```

Для Notification Service используется один процесс: WebSocket-подключения
хранятся в памяти процесса. Клиентская страница и health-проверка отдаются
тем же WebSocket-сервером через `process_request`:

- `http://localhost:8001/` — клиентская страница;
- `http://localhost:8001/health` — состояние сервиса и брокера;
- `ws://localhost:8001/ws` — WebSocket; JWT передаётся первым auth-сообщением.

## 9. Соответствие требованиям ЛР4

| Требование | Реализация | Статус |
|---|---|---|
| API публикует события при значимых действиях | `src/events/publisher.py`, роутеры задач/датасетов/пайплайнов | выполнено |
| Notification Service подписан на очередь | `src/notification/consumer.py` | выполнено |
| Notification Service формирует уведомления | `src/notification/formatter.py` | выполнено |
| WebSocket-интерфейс | `src/notification/main.py`, `/ws` | выполнено |
| Клиент получает уведомления | `src/notification/static/index.html` | выполнено |
| Отдельные процессы API, Notification Service, клиент | три процесса + браузер | выполнено |
| JSON-сериализация | `EVENT_SERIALIZER=json` | выполнено |
| pickle-сериализация | `EVENT_SERIALIZER=pickle` и `format=pickle` | выполнено |
| WebSocket через методы библиотеки `websockets` | `serve`, `async for`, `send`, `close` в `src/notification/main.py` | выполнено |
| API Service через uvicorn | `uvicorn src.api.main:app` | выполнено |

## 10. Соответствие технологиям курса

| Технология | Где используется | Статус |
|---|---|---|
| SQLAlchemy | модели и CRUD | выполнено |
| Pydantic | REST-схемы и модель события | выполнено |
| FastAPI | API Service | выполнено |
| gRPC | вычислительный сервис | выполнено |
| RabbitMQ | события API → Notification Service | выполнено |
| WebSocket | доставка уведомлений клиенту | выполнено |
| JWT | REST и WebSocket-аутентификация | выполнено |
| JSON | события и браузерный WebSocket | выполнено |
| pickle | альтернативная сериализация RabbitMQ/WebSocket | выполнено |
| Protocol Buffers | контракт gRPC | выполнено |
| Docker | RabbitMQ в контейнере; полная система — ЛР5 | частично |
| Uvicorn | API Service и другие лабораторные | выполнено |
| websockets | Notification Service | выполнено |

Notification Service намеренно не использует uvicorn: сервер WebSocket
реализован напрямую через методы библиотеки `websockets` (`serve`,
`async for`, `send`, `close`).

## 11. Демонстрация ack и возврата сообщения в очередь

Для разделения графиков `Deliver (manual ack)` и `Consumer ack` добавлена
задержка перед подтверждением сообщения.

### Переменные окружения

```env
NOTIFICATION_PROCESS_DELAY=3
NOTIFICATION_PREFETCH=1
NOTIFICATION_REQUEUE_DEMO=1
NOTIFICATION_REQUEUE_EVENT=job.created
```

- `NOTIFICATION_PROCESS_DELAY` — сколько секунд ждать перед `ack`;
- `NOTIFICATION_PREFETCH` — сколько сообщений consumer берёт одновременно;
- `NOTIFICATION_REQUEUE_DEMO` — включить демонстрацию `nack(requeue=True)`;
- `NOTIFICATION_REQUEUE_EVENT` — событие, которое возвращается в очередь
  при первой доставке.

### Запуск демонстрации

```powershell
$env:NOTIFICATION_PROCESS_DELAY="3"
$env:NOTIFICATION_PREFETCH="1"
$env:NOTIFICATION_REQUEUE_DEMO="1"
$env:NOTIFICATION_REQUEUE_EVENT="job.created"

.\.venv\Scripts\python.exe -m src.notification.main
```

В логах будет видно:

```text
REQUEUE demo: event=job.created delivery_tag=... redelivered=False
event=job.created user=15 delivered=1 redelivered=True
ACK delay 3.00s: event=job.created delivery_tag=...
```

### Что смотреть в RabbitMQ UI

Очередь `notifications` → **Message rates**:

- `Deliver (manual ack)` — момент выдачи сообщения consumer'у;
- `Consumer ack` — момент подтверждения.

Из-за задержки `Consumer ack` появляется позже `Deliver`, а не накладывается
на него.

Для возврата сообщения:

- `Unacked` на короткое время увеличивается;
- после `nack(requeue=True)` сообщение возвращается в `Ready`;
- при повторной доставке у сообщения `redelivered=True`;
- после успешной обработки появляется `Consumer ack`.

Чтобы сбросить демонстрационный режим, убери переменные или задай:

```powershell
$env:NOTIFICATION_PROCESS_DELAY="0"
$env:NOTIFICATION_REQUEUE_DEMO="0"
```
