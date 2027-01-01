"""Dubbing conversion jobs API routes and WebSocket live progress."""
import asyncio
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import SessionLocal, get_db
from app.deps import get_current_user
from app.models import Language, ProcessingJob, Project, Subscription, UsageRecord, User, VideoFile
from app.schemas import DubbingStartRequest, ProcessingJobResponse
from app.security import decode_access_token
from app.workers.celery_app import dispatch_dubbing_job

router = APIRouter(tags=["dubbing"])


@router.post("/api/dubbing/start", response_model=ProcessingJobResponse, status_code=status.HTTP_202_ACCEPTED)
def start_dubbing(
    payload: DubbingStartRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(Project.id == payload.project_id).first()
    if not project or (project.user_id != current_user.id and current_user.role != "admin"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")

    source = (
        db.query(VideoFile)
        .filter(VideoFile.project_id == project.id, VideoFile.kind == "source")
        .first()
    )
    if not source:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Upload a movie file before starting conversion.",
        )

    lang = db.query(Language).filter(Language.code == payload.target_language, Language.is_enabled.is_(True)).first()
    if not lang:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported target language '{payload.target_language}'.",
        )

    if current_user.role != "admin":
        sub = (
            db.query(Subscription)
            .filter(Subscription.user_id == current_user.id, Subscription.status == "active")
            .order_by(Subscription.created_at.desc())
            .first()
        )
        if sub and sub.monthly_minutes_quota > 0:
            window_start = datetime.now(timezone.utc) - timedelta(days=30)
            used_minutes = (
                db.query(func.coalesce(func.sum(UsageRecord.minutes_processed), 0.0))
                .filter(
                    UsageRecord.user_id == current_user.id,
                    UsageRecord.created_at >= window_start,
                )
                .scalar()
                or 0.0
            )
            requested_minutes = (source.duration_seconds or 0.0) / 60.0
            if used_minutes >= sub.monthly_minutes_quota or (used_minutes + requested_minutes) > sub.monthly_minutes_quota:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Monthly dubbing quota exceeded ({used_minutes:.1f}/{sub.monthly_minutes_quota} minutes used).",
                )

    job = ProcessingJob(
        project_id=project.id,
        status="queued",
        current_stage="Queued",
        progress_percent=0.0,
        source_language=payload.source_language,
        target_language=payload.target_language,
        quality_mode=payload.quality_mode,
        preserve_background_audio=payload.preserve_background_audio,
        use_demucs=payload.use_demucs,
        speech_speed=payload.speech_speed,
        voice_preferences=payload.voice_preferences,
    )
    db.add(job)
    project.target_language_code = payload.target_language
    project.quality_mode = payload.quality_mode
    project.status = "processing"
    db.commit()
    db.refresh(job)

    task_id = dispatch_dubbing_job(job.id)
    job.celery_task_id = task_id
    db.commit()
    db.refresh(job)
    return ProcessingJobResponse.model_validate(job)


@router.get("/api/jobs/{job_id}", response_model=ProcessingJobResponse)
def get_job(
    job_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
    project = db.query(Project).filter(Project.id == job.project_id).first()
    if not project or (project.user_id != current_user.id and current_user.role != "admin"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
    return ProcessingJobResponse.model_validate(job)


@router.post("/api/jobs/{job_id}/cancel", response_model=ProcessingJobResponse)
def cancel_job(
    job_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
    project = db.query(Project).filter(Project.id == job.project_id).first()
    if not project or (project.user_id != current_user.id and current_user.role != "admin"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")

    if job.status in {"completed", "failed", "cancelled"}:
        return ProcessingJobResponse.model_validate(job)

    job.status = "cancelled"
    job.current_stage = "Cancelled"
    project.status = "cancelled"
    db.commit()
    db.refresh(job)
    return ProcessingJobResponse.model_validate(job)


def _extract_ws_token(websocket: WebSocket) -> str | None:
    token = websocket.query_params.get("token")
    if token:
        return token.strip()
    auth_header = websocket.headers.get("authorization", "")
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip()
    return None


@router.websocket("/ws/jobs/{job_id}")
async def job_progress_ws(websocket: WebSocket, job_id: str):
    token = _extract_ws_token(websocket)
    claims = decode_access_token(token) if token else None
    user_id = claims.get("sub") if claims else None
    if not user_id:
        await websocket.close(code=1008, reason="Authentication required.")
        return

    db = SessionLocal()
    try:
        user = db.query(User).filter(User.id == user_id, User.is_active.is_(True)).first()
        job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
        project = db.query(Project).filter(Project.id == job.project_id).first() if job else None
        if not user or not job or not project or (project.user_id != user.id and user.role != "admin"):
            await websocket.close(code=1008, reason="Forbidden.")
            return
    finally:
        db.close()

    await websocket.accept()
    try:
        while True:
            db = SessionLocal()
            try:
                job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
                if not job:
                    await websocket.send_json({"error": "Job not found"})
                    break
                payload = {
                    "id": job.id,
                    "status": job.status,
                    "current_stage": job.current_stage,
                    "progress_percent": job.progress_percent,
                    "completed_chunks": job.completed_chunks,
                    "total_chunks": job.total_chunks,
                    "error_message": job.error_message,
                    "provider_report": job.provider_report,
                    "validation_report": job.validation_report,
                }
                await websocket.send_json(payload)
                if job.status in {"completed", "failed", "cancelled"}:
                    break
            finally:
                db.close()
            await asyncio.sleep(1.2)
    except WebSocketDisconnect:
        pass
