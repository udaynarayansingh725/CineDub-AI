"""Download links for converted MP4 movies and SRT/VTT subtitles."""
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.deps import get_current_user
from app.models import ProcessingJob, Project, Subtitle, User, VideoFile
from app.schemas import DownloadLinkResponse, SubtitleDownloadResponse
from app.storage import get_storage

router = APIRouter(tags=["downloads"])
settings = get_settings()


@router.get("/api/download/{project_id}", response_model=DownloadLinkResponse)
def get_download_link(
    project_id: str,
    kind: str = Query("output", pattern="^(output|source)$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project or (project.user_id != current_user.id and current_user.role != "admin"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")

    vf = (
        db.query(VideoFile)
        .filter(VideoFile.project_id == project.id, VideoFile.kind == kind)
        .order_by(VideoFile.created_at.desc())
        .first()
    )
    if not vf:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No {kind} video available yet for this project.",
        )

    latest_job = (
        db.query(ProcessingJob)
        .filter(ProcessingJob.project_id == project.id, ProcessingJob.status == "completed")
        .order_by(ProcessingJob.completed_at.desc())
        .first()
    )
    storage = get_storage()
    url = storage.generate_download_url(vf.storage_key, vf.original_filename)
    resolution = f"{vf.width}x{vf.height}" if vf.width and vf.height else None
    comparison = (latest_job.validation_report or {}).get("comparison") if latest_job else None

    return DownloadLinkResponse(
        project_id=project.id,
        filename=vf.original_filename,
        download_url=url,
        expires_in_seconds=settings.signed_url_expire_seconds,
        file_size_bytes=vf.file_size_bytes,
        resolution=resolution,
        fps=vf.fps,
        video_codec=vf.video_codec,
        stream_copied=vf.stream_copied,
        duration_seconds=vf.duration_seconds,
        comparison=comparison,
    )


@router.get("/api/subtitles/{project_id}", response_model=SubtitleDownloadResponse)
def get_subtitle_link(
    project_id: str,
    fmt: str = Query("srt", alias="format", pattern="^(srt|vtt)$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project or (project.user_id != current_user.id and current_user.role != "admin"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")

    sub = (
        db.query(Subtitle)
        .filter(Subtitle.project_id == project.id, Subtitle.format == fmt)
        .order_by(Subtitle.created_at.desc())
        .first()
    )
    if not sub:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No {fmt.upper()} subtitles generated yet for this project.",
        )

    storage = get_storage()
    filename = f"{project.id}_{sub.language_code}.{fmt}"
    url = storage.generate_download_url(sub.storage_key, filename)
    return SubtitleDownloadResponse(
        project_id=project.id,
        language_code=sub.language_code,
        format=fmt,
        download_url=url,
        expires_in_seconds=settings.signed_url_expire_seconds,
        content_preview=sub.content_preview,
    )
