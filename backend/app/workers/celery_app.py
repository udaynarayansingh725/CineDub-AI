"""Celery worker app and background job dispatcher."""
from concurrent.futures import ThreadPoolExecutor
import logging

from app.config import get_settings

logger = logging.getLogger("cinedub.worker")
settings = get_settings()

_local_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="cinedub-job")

try:
    from celery import Celery

    celery_app = Celery(
        "cinedub_ai",
        broker=settings.celery_broker_url,
        backend=settings.celery_result_backend,
    )
    celery_app.conf.update(
        task_serializer="json",
        result_serializer="json",
        accept_content=["json"],
        task_track_started=True,
        worker_prefetch_multiplier=1,
    )

    @celery_app.task(name="cinedub.run_dubbing_job", bind=True)
    def run_dubbing_job_task(self, job_id: str):
        from app.pipeline.orchestrator import run_dubbing_pipeline

        run_dubbing_pipeline(job_id)
        return {"job_id": job_id, "status": "finished"}

except Exception as exc:  # pragma: no cover
    celery_app = None
    run_dubbing_job_task = None
    logger.warning("Celery initialization skipped: %s", exc)


def dispatch_dubbing_job(job_id: str) -> str:
    """Dispatch a dubbing job to Celery/Redis, or local worker pool when configured."""
    if not settings.use_local_worker and run_dubbing_job_task is not None:
        async_result = run_dubbing_job_task.delay(job_id)
        return str(async_result.id)

    from app.pipeline.orchestrator import run_dubbing_pipeline

    _local_executor.submit(run_dubbing_pipeline, job_id)
    return f"local-{job_id[:8]}"
