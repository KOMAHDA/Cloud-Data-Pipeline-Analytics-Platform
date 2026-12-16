# ЛР5 — запуск через Docker Compose

## Состав

| Сервис | Контейнер | Наружу |
|---|---|---|
| PostgreSQL | `postgres` | только внутри сети |
| RabbitMQ | `rabbitmq` | `localhost:5672`, UI `localhost:15672` |
| gRPC Service | `grpc` | только внутри сети |
| API Service | `api1`, `api2` | через Nginx `localhost:8080` |
| Notification Service | `notification` | `localhost:8001` |
| Nginx | `nginx` | `localhost:8080` |

## Подготовка

Если RabbitMQ уже запущен отдельным контейнером на 5672, останови его:

```powershell
docker stop rabbitmq
```

Скопируй env-файл:

```powershell
Copy-Item .env.docker.example .env.docker
```

В `.env.docker` лежат пользователи, пароли, JWT-секрет, адреса сервисов и данные администратора.

## Запуск

```powershell
docker compose up --build -d
docker compose ps
```

Все сервисы должны быть `healthy`/`Up`. `migrate` должен завершиться с кодом `0`.

## Куда заходить

- API через Nginx: `http://localhost:8080/docs`
- Health API: `http://localhost:8080/health`
- Notification Service: `http://localhost:8001/`
- Health Notification: `http://localhost:8001/health`
- RabbitMQ UI: `http://localhost:15672`
  - логин: `pipeline`
  - пароль: `pipeline_pass`
- PostgreSQL: только внутри Docker-сети, БД `pipeline_db`, пользователь `pipeline`.
  Порт на хост не публикуется. Подключиться можно из контейнера:
  `docker compose exec postgres psql -U pipeline -d pipeline_db`

## Проверка двух API

```powershell
1..6 | ForEach-Object {
  (Invoke-WebRequest -UseBasicParsing http://localhost:8080/health).Content
}
```

Ответы должны чередоваться:

```text
{"status":"ok","instance":"api1"}
{"status":"ok","instance":"api2"}
```

Остановить один API:

```powershell
docker compose stop api2
```

Nginx продолжит обслуживать запросы через `api1`. Запустить обратно:

```powershell
docker compose start api2
```

## Данные

Seed создаёт:

- администратора `admin@example.com` / `admin123`;
- алгоритмы `alg_clean` и `alg_ml`;
- опубликованный пайплайн `Demo pipeline`.

Клиента можно зарегистрировать через `POST /register`, затем войти через `POST /login`.

## Постоянное хранение

- PostgreSQL: volume `postgres_data`;
- RabbitMQ: volume `rabbitmq_data`;
- загруженные файлы: volume `uploads_data`.

Проверка:

```powershell
docker compose down
docker compose up -d
```

Данные в PostgreSQL должны сохраниться.

Полный сброс:

```powershell
docker compose down -v
```

## Логи

```powershell
docker compose logs -f api1 api2
docker compose logs -f grpc
docker compose logs -f notification
docker compose logs migrate
```
