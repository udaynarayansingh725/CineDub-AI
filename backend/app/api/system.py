"""Health, subscriptions, admin overview, and Prometheus metrics routes."""
from fastapi import APIRouter, Depends, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, generate_latest
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.deps import get_current_user, require_admin
from app.media.ffprobe_inspector import is_binary_available
from app.models import ProcessingJob, Project, Subscription, UsageRecord, User
from app.schemas import AdminOverviewResponse, SubscriptionResponse

router = APIRouter(tags=["system"])
settings = get_settings()

REQUEST_COUNTER = Counter("cinedub_health_checks_total", "Total health check requests")


@router.get("/api/health")
def health():
    REQUEST_COUNTER.inc()
    return {
        "status": "ok",
        "app": settings.app_name,
        "env": settings.app_env,
        "ffmpeg_available": is_binary_available(settings.ffmpeg_binary),
        "ffprobe_available": is_binary_available(settings.ffprobe_binary),
        "storage_backend": settings.storage_backend,
        "use_local_worker": settings.use_local_worker,
    }


@router.get("/metrics")
def metrics():
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@router.get("/api/subscriptions/me", response_model=SubscriptionResponse | None)
def get_my_subscription(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sub = (
        db.query(Subscription)
        .filter(Subscription.user_id == current_user.id)
        .order_by(Subscription.created_at.desc())
        .first()
    )
    return SubscriptionResponse.model_validate(sub) if sub else None


@router.get("/api/admin/overview", response_model=AdminOverviewResponse)
def admin_overview(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    total_users = db.query(User).count()
    total_projects = db.query(Project).count()
    total_jobs = db.query(ProcessingJob).count()
    completed_jobs = db.query(ProcessingJob).filter(ProcessingJob.status == "completed").count()
    failed_jobs = db.query(ProcessingJob).filter(ProcessingJob.status == "failed").count()
    active_jobs = db.query(ProcessingJob).filter(ProcessingJob.status.in_(["queued", "running"])).count()
    total_minutes = db.query(func.coalesce(func.sum(UsageRecord.minutes_processed), 0.0)).scalar() or 0.0

    return AdminOverviewResponse(
        total_users=total_users,
        total_projects=total_projects,
        total_jobs=total_jobs,
        completed_jobs=completed_jobs,
        failed_jobs=failed_jobs,
        active_jobs=active_jobs,
        total_minutes_processed=round(float(total_minutes), 2),
        ffmpeg_available=is_binary_available(settings.ffmpeg_binary),
        ffprobe_available=is_binary_available(settings.ffprobe_binary),
        storage_backend=settings.storage_backend,
        configured_providers={
            "stt": settings.stt_provider,
            "diarization": settings.diarization_provider,
            "translation": settings.translation_provider,
            "translation_api_key_set": bool(settings.openai_api_key or settings.gemini_api_key),
            "tts": settings.tts_provider,
            "elevenlabs_key_set": bool(settings.elevenlabs_api_key),
            "azure_speech_key_set": bool(settings.azure_speech_key and settings.azure_speech_region),
            "demucs_enabled": settings.enable_demucs,
        },
    )
