"""Pydantic v2 request/response schemas for CineDub AI."""
from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# --- Auth ---
class UserRegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=128)


class UserLoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: EmailStr
    full_name: str
    role: str
    is_active: bool
    created_at: datetime


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class ProfileUpdateRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)


# --- Languages & Voices ---
class VoiceProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    provider: str
    provider_voice_id: str
    name: str
    gender: str
    style: str
    preview_url: Optional[str] = None
    is_cloned: bool
    consent_verified: bool


class LanguageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    code: str
    name: str
    native_name: str
    is_enabled: bool
    supports_tts: bool
    supports_stt: bool
    default_edge_voice_male: Optional[str] = None
    default_edge_voice_female: Optional[str] = None
    voice_profiles: list[VoiceProfileResponse] = []


# --- Video File & Metadata ---
class VideoFileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    kind: str
    original_filename: str
    mime_type: Optional[str] = None
    file_size_bytes: int
    container_format: Optional[str] = None
    video_codec: Optional[str] = None
    audio_codec: Optional[str] = None
    pixel_format: Optional[str] = None
    color_space: Optional[str] = None
    width: Optional[int] = None
    height: Optional[int] = None
    fps: Optional[float] = None
    fps_rational: Optional[str] = None
    aspect_ratio: Optional[str] = None
    video_bitrate: Optional[int] = None
    audio_bitrate: Optional[int] = None
    audio_sample_rate: Optional[int] = None
    audio_channels: Optional[int] = None
    duration_seconds: Optional[float] = None
    stream_copied: bool
    created_at: datetime


# --- Jobs ---
class ProcessingJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    status: str
    current_stage: str
    progress_percent: float
    source_language: Optional[str] = None
    target_language: str
    quality_mode: str
    preserve_background_audio: bool
    use_demucs: bool
    speech_speed: float
    total_chunks: int
    completed_chunks: int
    provider_report: Optional[dict[str, Any]] = None
    validation_report: Optional[dict[str, Any]] = None
    error_message: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


# --- Projects ---
class ProjectCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: Optional[str] = Field(default=None, max_length=2000)
    target_language_code: Optional[str] = Field(default="hi", max_length=16)
    quality_mode: Literal["original", "high", "balanced"] = "original"
    rights_confirmed: bool = False


class ProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    title: str
    description: Optional[str] = None
    source_language_code: Optional[str] = None
    target_language_code: Optional[str] = None
    quality_mode: str
    status: str
    rights_confirmed: bool
    created_at: datetime
    updated_at: datetime
    video_files: list[VideoFileResponse] = []
    latest_job: Optional[ProcessingJobResponse] = None


# --- Upload ---
class UploadInitiateRequest(BaseModel):
    project_id: str
    filename: str = Field(min_length=1, max_length=255)
    file_size_bytes: int = Field(gt=0)
    content_type: str = "video/mp4"
    multipart: bool = False
    rights_confirmed: bool = True


class UploadInitiateResponse(BaseModel):
    project_id: str
    object_key: str
    storage_backend: str
    upload_url: str
    upload_method: str = "PUT"
    multipart: bool = False
    upload_id: Optional[str] = None
    expires_in_seconds: int
    part_size_bytes: Optional[int] = None


class UploadCompleteRequest(BaseModel):
    project_id: str
    object_key: str
    filename: str
    file_size_bytes: Optional[int] = None
    upload_id: Optional[str] = None
    parts: Optional[list[dict[str, Any]]] = None


# --- Dubbing ---
class DubbingStartRequest(BaseModel):
    project_id: str
    target_language: str = Field(min_length=2, max_length=16)
    source_language: Optional[str] = Field(default=None, max_length=16)
    quality_mode: Literal["original", "high", "balanced"] = "original"
    preserve_background_audio: bool = True
    use_demucs: bool = False
    speech_speed: float = Field(default=1.0, ge=0.75, le=1.35)
    voice_preferences: Optional[dict[str, str]] = None


# --- Downloads ---
class DownloadLinkResponse(BaseModel):
    project_id: str
    filename: str
    download_url: str
    expires_in_seconds: int
    file_size_bytes: int
    resolution: Optional[str] = None
    fps: Optional[float] = None
    video_codec: Optional[str] = None
    stream_copied: bool = False
    duration_seconds: Optional[float] = None
    comparison: Optional[dict[str, Any]] = None


class SubtitleDownloadResponse(BaseModel):
    project_id: str
    language_code: str
    format: str
    download_url: str
    expires_in_seconds: int
    content_preview: Optional[str] = None


# --- Subscriptions & Admin ---
class SubscriptionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    plan_name: str
    status: str
    monthly_minutes_quota: int
    max_file_size_mb: int
    max_resolution: str
    renews_at: Optional[datetime] = None


class AdminOverviewResponse(BaseModel):
    total_users: int
    total_projects: int
    total_jobs: int
    completed_jobs: int
    failed_jobs: int
    active_jobs: int
    total_minutes_processed: float
    ffmpeg_available: bool
    ffprobe_available: bool
    storage_backend: str
    configured_providers: dict[str, Any]
