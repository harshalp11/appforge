"""
Celery application setup.

Connects to the Redis container already defined in docker-compose.yml.
"""

from celery import Celery
from app.config import get_settings

settings = get_settings()

celery_app = Celery(
    "appforge",
    broker=settings.redis_url,
    backend=settings.redis_url,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    # Keep timeouts short while everything runs on local Ollama —
    # raise these later if a bigger model makes single steps slower.
    task_soft_time_limit=1200,
    task_time_limit=1320,
)

# Ensures Celery discovers the @celery_app.task functions below
import app.queue.tasks  # noqa: E402,F401