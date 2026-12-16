import os
from dotenv import load_dotenv

load_dotenv()

DB_USER = os.getenv("DB_USER", "postgres")
DB_PASS = os.getenv("DB_PASS", "postgres")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME", "pipeline_db")

GRPC_HOST = os.getenv("GRPC_HOST", "localhost")
GRPC_PORT = int(os.getenv("GRPC_PORT", "50051"))

RABBITMQ_URL = os.getenv("RABBITMQ_URL", "amqp://guest:guest@localhost:5672/")
RABBITMQ_EXCHANGE = os.getenv("RABBITMQ_EXCHANGE", "pipeline.events")
NOTIFICATION_QUEUE = os.getenv("NOTIFICATION_QUEUE", "notifications")
NOTIFICATION_HOST = os.getenv("NOTIFICATION_HOST", "0.0.0.0")
NOTIFICATION_PORT = int(os.getenv("NOTIFICATION_PORT", "8001"))
EVENT_SERIALIZER = os.getenv("EVENT_SERIALIZER", "json").strip().lower()
if EVENT_SERIALIZER not in ("json", "pickle"):
    EVENT_SERIALIZER = "json"

NOTIFICATION_PROCESS_DELAY = float(os.getenv("NOTIFICATION_PROCESS_DELAY", "0"))
if NOTIFICATION_PROCESS_DELAY < 0:
    NOTIFICATION_PROCESS_DELAY = 0.0
NOTIFICATION_PREFETCH = int(os.getenv("NOTIFICATION_PREFETCH", "10"))
if NOTIFICATION_PREFETCH < 1:
    NOTIFICATION_PREFETCH = 1
NOTIFICATION_REQUEUE_DEMO = os.getenv(
    "NOTIFICATION_REQUEUE_DEMO", "0"
).strip().lower() in {"1", "true", "yes", "on"}
NOTIFICATION_REQUEUE_EVENT = os.getenv(
    "NOTIFICATION_REQUEUE_EVENT", "job.created"
).strip()

DATABASE_URL = f"postgresql+psycopg2://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/{DB_NAME}"