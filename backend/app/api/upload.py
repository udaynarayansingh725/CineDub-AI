"""Upload initiation, completion, signed local storage endpoints, and metadata inspection."""
from pathlib import Path
import re
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.deps import get_current_user
from app.media.ffprobe_inspector import inspect_media, is_binary_available
from app.models import Project, Subscription, User, VideoFile
from app.schemas import (
    UploadCompleteRequest,
    UploadInitiateRequest,
    UploadInitiateResponse,
    VideoFileResponse,
)
from app.security import verify_storage_token
from app.storage import ALLOWED_VIDEO_EXTENSIONS, LocalStorageProvider, get_storage

router = APIRouter(tags=["upload"])
settings = get_settings()


def _safe_filename(name: str) -> str:
    clean = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(name).name)
    return clean[:180] or "movie.mp4"


@router.post("/api/upload/initiate", response_model=UploadInitiateResponse)
def initiate_upload(
    payload: UploadInitiateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(Project.id == payload.project_id).first()
    if not project or (project.user_id != current_user.id and current_user.role != "admin"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")

    if not payload.rights_confirmed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please confirm you have authorization to convert this video.",
        )

    ext = Path(payload.filename).suffix.lower()
    if ext not in ALLOWED_VIDEO_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported video format '{ext}'. Allowed formats: {', '.join(sorted(ALLOWED_VIDEO_EXTENSIONS))}.",
        )

    max_allowed_bytes = settings.max_upload_size_bytes
    if current_user.role != "admin":
        sub = (
            db.query(Subscription)
            .filter(Subscription.user_id == current_user.id, Subscription.status == "active")
            .order_by(Subscription.created_at.desc())
            .first()
        )
        if sub and sub.max_file_size_mb > 0:
            max_allowed_bytes = min(max_allowed_bytes, sub.max_file_size_mb * 1024 * 1024)

    if payload.file_size_bytes > max_allowed_bytes:
        max_mb = max_allowed_bytes // (1024 * 1024)
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {max_mb} MB for your plan.",
        )

    safe_name = _safe_filename(payload.filename)
    object_key = f"projects/{project.id}/source/{uuid.uuid4().hex}_{safe_name}"
    storage = get_storage()
    signed = storage.generate_upload_url(
        object_key=object_key,
        content_type=payload.content_type,
        multipart=payload.multipart,
    )

    project.status = "uploading"
    project.rights_confirmed = True
    db.commit()

    return UploadInitiateResponse(
        project_id=project.id,
        object_key=object_key,
        storage_backend=settings.storage_backend,
        **signed,
    )


@router.post("/api/upload/complete", response_model=VideoFileResponse)
def complete_upload(
    payload: UploadCompleteRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(Project.id == payload.project_id).first()
    if not project or (project.user_id != current_user.id and current_user.role != "admin"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")

    expected_prefix = f"projects/{project.id}/"
    if not payload.object_key.startswith(expected_prefix) or ".." in payload.object_key:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid object key for this project.",
        )

    storage = get_storage()
    if not storage.exists(payload.object_key):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file was not found in storage.",
        )

    actual_size = storage.file_size(payload.object_key)
    meta_dict = {}
    container_format = None
    video_codec = None
    audio_codec = None
    pixel_format = None
    color_space = None
    color_primaries = None
    color_transfer = None
    width = None
    height = None
    fps = None
    fps_rational = None
    aspect_ratio = None
    video_bitrate = None
    audio_bitrate = None
    audio_sample_rate = None
    audio_channels = None
    duration_seconds = None

    if is_binary_available(settings.ffprobe_binary):
        local_tmp = Path(settings.temp_work_dir) / f"probe_{uuid.uuid4().hex}{Path(payload.filename).suffix or '.mp4'}"
        try:
            probe_path = storage.get_local_path(payload.object_key, download_to=None if settings.storage_backend == "local" else local_tmp)
            meta = inspect_media(probe_path)
            if meta.duration_seconds and meta.duration_seconds > settings.max_video_duration_seconds:
                storage.delete(payload.object_key)
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Video duration exceeds limit of {settings.max_video_duration_seconds} seconds.",
                )
            meta_dict = meta.to_dict()
            container_format = meta.container_format
            video_codec = meta.video_codec
            audio_codec = meta.audio_codec
            pixel_format = meta.pixel_format
            color_space = meta.color_space
            color_primaries = meta.color_primaries
            color_transfer = meta.color_transfer
            width = meta.width
            height = meta.height
            fps = meta.fps
            fps_rational = meta.fps_rational
            aspect_ratio = meta.aspect_ratio
            video_bitrate = meta.video_bitrate
            audio_bitrate = meta.audio_bitrate
            audio_sample_rate = meta.audio_sample_rate
            audio_channels = meta.audio_channels
            duration_seconds = meta.duration_seconds
        finally:
            if local_tmp.exists():
                local_tmp.unlink(missing_ok=True)
    else:
        meta_dict = {"probe_warning": "FFprobe is not installed on this server; metadata inspection deferred until processing."}

    vf = VideoFile(
        project_id=project.id,
        kind="source",
        storage_key=payload.object_key,
        original_filename=Path(payload.filename).name,
        mime_type=f"video/{Path(payload.filename).suffix.lstrip('.') or 'mp4'}",
        file_size_bytes=actual_size,
        container_format=container_format,
        video_codec=video_codec,
        audio_codec=audio_codec,
        pixel_format=pixel_format,
        color_space=color_space,
        color_primaries=color_primaries,
        color_transfer=color_transfer,
        width=width,
        height=height,
        fps=fps,
        fps_rational=fps_rational,
        aspect_ratio=aspect_ratio,
        video_bitrate=video_bitrate,
        audio_bitrate=audio_bitrate,
        audio_sample_rate=audio_sample_rate,
        audio_channels=audio_channels,
        duration_seconds=duration_seconds,
        stream_copied=False,
        metadata_json=meta_dict,
    )
    db.add(vf)
    project.status = "uploaded"
    db.commit()
    db.refresh(vf)
    return VideoFileResponse.model_validate(vf)


@router.put("/api/storage/local/upload")
async def local_signed_upload(
    request: Request,
    key: str = Query(...),
    expires: int = Query(...),
    sig: str = Query(...),
):
    if not verify_storage_token(key, "upload", expires, sig):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid or expired upload signature.")
    storage = get_storage()
    if not isinstance(storage, LocalStorageProvider):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Local storage is not enabled.")

    dest = storage._resolve_safe(key)
    dest.parent.mkdir(parents=True, exist_ok=True)
    total = 0
    with open(dest, "wb") as f:
        async for chunk in request.stream():
            total += len(chunk)
            if total > settings.max_upload_size_bytes:
                f.close()
                dest.unlink(missing_ok=True)
                raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="File too large.")
            f.write(chunk)
    return {"ok": True, "key": key, "bytes_written": total}


@router.get("/api/storage/local/download")
def local_signed_download(
    key: str = Query(...),
    filename: str = Query("download.bin"),
    expires: int = Query(...),
    sig: str = Query(...),
):
    if not verify_storage_token(key, "download", expires, sig):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid or expired download signature.")
    storage = get_storage()
    if not isinstance(storage, LocalStorageProvider):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Local storage is not enabled.")
    path = storage._resolve_safe(key)
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found.")
    return FileResponse(path, filename=Path(filename).name)
