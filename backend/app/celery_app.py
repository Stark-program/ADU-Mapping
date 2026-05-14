from celery import Celery

from app.config import get_settings

settings = get_settings()

celery_app = Celery(
    "adu_workers",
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
    task_routes={
        "app.workers.batch_scanner.*": {"queue": "scanning"},
        "app.workers.contact_enricher.*": {"queue": "enrichment"},
        "app.workers.image_renderer.*": {"queue": "rendering"},
    },
)

celery_app.autodiscover_tasks(["app.workers"])
