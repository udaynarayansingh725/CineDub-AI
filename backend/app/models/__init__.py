"""SQLAlchemy ORM models for CineDub AI."""
import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.database import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TimestampMixin:
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=_uuid)
    email = Column(String(255), unique=True, nullable=False, index=True)
    full_name = Column(String(255), nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(32), default="user", nullable=False, index=True)  # user | admin
    is_active = Column(Boolean, default=True, nullable=False)

    projects = relationship("Project", back_populates="owner", cascade="all, delete-orphan")
    subscriptions = relationship("Subscription", back_populates="user", cascade="all, delete-orphan")
    usage_records = relationship("UsageRecord", back_populates="user", cascade="all, delete-orphan")


class Language(Base, TimestampMixin):
    __tablename__ = "languages"

    id = Column(String(36), primary_key=True, default=_uuid)
    code = Column(String(16), unique=True, nullable=False, index=True)  # en, hi, es, ...
    name = Column(String(100), nullable=False)
    native_name = Column(String(100), nullable=False)
    is_enabled = Column(Boolean, default=True, nullable=False)
    supports_tts = Column(Boolean, default=True, nullable=False)
    supports_stt = Column(Boolean, default=True, nullable=False)
    default_edge_voice_male = Column(String(120), nullable=True)
    default_edge_voice_female = Column(String(120), nullable=True)

    voice_profiles = relationship("VoiceProfile", back_populates="language", cascade="all, delete-orphan")


class VoiceProfile(Base, TimestampMixin):
    __tablename__ = "voice_profiles"

    id = Column(String(36), primary_key=True, default=_uuid)
    language_id = Column(String(36), ForeignKey("languages.id", ondelete="CASCADE"), nullable=False, index=True)
    provider = Column(String(64), nullable=False, index=True)  # elevenlabs | azure | edge_tts
    provider_voice_id = Column(String(160), nullable=False)
    name = Column(String(120), nullable=False)
    gender = Column(String(32), default="neutral", nullable=False)  # male | female | neutral
    style = Column(String(64), default="cinematic", nullable=False)
    preview_url = Column(String(512), nullable=True)
    is_cloned = Column(Boolean, default=False, nullable=False)
    consent_verified = Column(Boolean, default=False, nullable=False)

    language = relationship("Language", back_populates="voice_profiles")


class Project(Base, TimestampMixin):
    __tablename__ = "projects"

    id = Column(String(36), primary_key=True, default=_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    source_language_code = Column(String(16), nullable=True)
    target_language_code = Column(String(16), nullable=True)
    quality_mode = Column(String(32), default="original", nullable=False)  # original | high | balanced
    status = Column(String(48), default="draft", nullable=False, index=True)
    # draft | uploading | uploaded | processing | completed | failed | cancelled
    rights_confirmed = Column(Boolean, default=False, nullable=False)

    owner = relationship("User", back_populates="projects")
    video_files = relationship("VideoFile", back_populates="project", cascade="all, delete-orphan")
    jobs = relationship("ProcessingJob", back_populates="project", cascade="all, delete-orphan")
    speakers = relationship("Speaker", back_populates="project", cascade="all, delete-orphan")
    segments = relationship("DialogueSegment", back_populates="project", cascade="all, delete-orphan")
    subtitles = relationship("Subtitle", back_populates="project", cascade="all, delete-orphan")


class VideoFile(Base, TimestampMixin):
    __tablename__ = "video_files"

    id = Column(String(36), primary_key=True, default=_uuid)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    kind = Column(String(32), nullable=False, index=True)  # source | output
    storage_key = Column(String(512), nullable=False, unique=True)
    original_filename = Column(String(255), nullable=False)
    mime_type = Column(String(120), nullable=True)
    file_size_bytes = Column(BigInteger, default=0, nullable=False)
    container_format = Column(String(64), nullable=True)
    video_codec = Column(String(64), nullable=True)
    audio_codec = Column(String(64), nullable=True)
    pixel_format = Column(String(64), nullable=True)
    color_space = Column(String(64), nullable=True)
    color_primaries = Column(String(64), nullable=True)
    color_transfer = Column(String(64), nullable=True)
    width = Column(Integer, nullable=True)
    height = Column(Integer, nullable=True)
    fps = Column(Float, nullable=True)
    fps_rational = Column(String(32), nullable=True)
    aspect_ratio = Column(String(32), nullable=True)
    video_bitrate = Column(Integer, nullable=True)
    audio_bitrate = Column(Integer, nullable=True)
    audio_sample_rate = Column(Integer, nullable=True)
    audio_channels = Column(Integer, nullable=True)
    duration_seconds = Column(Float, nullable=True)
    stream_copied = Column(Boolean, default=False, nullable=False)
    metadata_json = Column(JSON, nullable=True)

    project = relationship("Project", back_populates="video_files")


class ProcessingJob(Base, TimestampMixin):
    __tablename__ = "processing_jobs"

    id = Column(String(36), primary_key=True, default=_uuid)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    celery_task_id = Column(String(128), nullable=True, index=True)
    status = Column(String(48), default="queued", nullable=False, index=True)
    # queued | running | completed | failed | cancelled
    current_stage = Column(String(64), default="Queued", nullable=False)
    progress_percent = Column(Float, default=0.0, nullable=False)
    source_language = Column(String(16), nullable=True)
    target_language = Column(String(16), nullable=False)
    quality_mode = Column(String(32), default="original", nullable=False)
    preserve_background_audio = Column(Boolean, default=True, nullable=False)
    use_demucs = Column(Boolean, default=False, nullable=False)
    speech_speed = Column(Float, default=1.0, nullable=False)
    voice_preferences = Column(JSON, nullable=True)
    total_chunks = Column(Integer, default=1, nullable=False)
    completed_chunks = Column(Integer, default=0, nullable=False)
    checkpoint_json = Column(JSON, nullable=True)
    provider_report = Column(JSON, nullable=True)
    validation_report = Column(JSON, nullable=True)
    error_message = Column(Text, nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    project = relationship("Project", back_populates="jobs")

    __table_args__ = (
        Index("ix_processing_jobs_project_created", "project_id", "created_at"),
    )


class Speaker(Base, TimestampMixin):
    __tablename__ = "speakers"

    id = Column(String(36), primary_key=True, default=_uuid)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    speaker_label = Column(String(64), nullable=False)  # SPEAKER_00, SPEAKER_01, ...
    display_name = Column(String(120), nullable=False)
    gender_estimate = Column(String(32), default="neutral", nullable=False)
    assigned_voice_profile_id = Column(String(36), ForeignKey("voice_profiles.id", ondelete="SET NULL"), nullable=True)

    project = relationship("Project", back_populates="speakers")
    segments = relationship("DialogueSegment", back_populates="speaker")

    __table_args__ = (
        UniqueConstraint("project_id", "speaker_label", name="uq_speaker_project_label"),
    )


class DialogueSegment(Base, TimestampMixin):
    __tablename__ = "dialogue_segments"

    id = Column(String(36), primary_key=True, default=_uuid)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    job_id = Column(String(36), ForeignKey("processing_jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    speaker_id = Column(String(36), ForeignKey("speakers.id", ondelete="SET NULL"), nullable=True)
    chunk_index = Column(Integer, default=0, nullable=False)
    segment_index = Column(Integer, nullable=False)
    start_time = Column(Float, nullable=False)
    end_time = Column(Float, nullable=False)
    original_text = Column(Text, nullable=False)
    translated_text = Column(Text, nullable=True)
    emotion = Column(String(48), nullable=True)
    audio_storage_key = Column(String(512), nullable=True)

    project = relationship("Project", back_populates="segments")
    speaker = relationship("Speaker", back_populates="segments")

    __table_args__ = (
        Index("ix_dialogue_segments_job_order", "job_id", "segment_index"),
    )


class Subtitle(Base, TimestampMixin):
    __tablename__ = "subtitles"

    id = Column(String(36), primary_key=True, default=_uuid)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    job_id = Column(String(36), ForeignKey("processing_jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    language_code = Column(String(16), nullable=False)
    format = Column(String(16), nullable=False)  # srt | vtt
    storage_key = Column(String(512), nullable=False, unique=True)
    content_preview = Column(Text, nullable=True)

    project = relationship("Project", back_populates="subtitles")


class Subscription(Base, TimestampMixin):
    __tablename__ = "subscriptions"

    id = Column(String(36), primary_key=True, default=_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    plan_name = Column(String(64), default="free", nullable=False)  # free | creator | studio | enterprise
    status = Column(String(32), default="active", nullable=False)
    monthly_minutes_quota = Column(Integer, default=30, nullable=False)
    max_file_size_mb = Column(Integer, default=1024, nullable=False)
    max_resolution = Column(String(32), default="1080p", nullable=False)
    renews_at = Column(DateTime(timezone=True), nullable=True)

    user = relationship("User", back_populates="subscriptions")


class UsageRecord(Base, TimestampMixin):
    __tablename__ = "usage_records"

    id = Column(String(36), primary_key=True, default=_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True)
    job_id = Column(String(36), ForeignKey("processing_jobs.id", ondelete="SET NULL"), nullable=True)
    minutes_processed = Column(Float, default=0.0, nullable=False)
    storage_bytes_used = Column(BigInteger, default=0, nullable=False)
    action = Column(String(64), nullable=False)  # dubbing | upload | export

    user = relationship("User", back_populates="usage_records")
