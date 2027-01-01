"""CineDub AI application configuration via Pydantic Settings."""
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # App
    app_name: str = "CineDub AI"
    app_env: str = "development"
    debug: bool = True
    secret_key: str = "dev-only-change-me-in-production-cinedub-ai-secret-key-2026"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 1440
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:80"

    # Database
    database_url: str = "sqlite:///./cinedub.db"

    # Redis & Celery
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/1"
    use_local_worker: bool = True

    # Storage
    storage_backend: str = "local"  # local | s3 | r2
    local_storage_dir: str = "./storage"
    signed_url_expire_seconds: int = 3600
    max_upload_size_mb: int = 10240
    max_video_duration_seconds: int = 14400

    # S3 / R2
    s3_bucket: str = "cinedub-media"
    s3_region: str = "auto"
    s3_endpoint_url: str = ""
    s3_access_key_id: str = ""
    s3_secret_access_key: str = ""
    s3_public_endpoint_url: str = ""

    # Media
    ffmpeg_binary: str = "ffmpeg"
    ffprobe_binary: str = "ffprobe"
    chunk_duration_seconds: int = 300
    chunk_overlap_seconds: int = 5
    max_chunk_retries: int = 3
    temp_work_dir: str = "./tmp_work"
    audio_output_bitrate: str = "256k"
    enable_demucs: bool = False
    demucs_model: str = "htdemucs"

    # AI Providers
    stt_provider: str = "faster_whisper"
    whisper_model: str = "small"
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"

    diarization_provider: str = "acoustic"
    huggingface_token: str = ""

    translation_provider: str = "openai"
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_translation_model: str = "gpt-4o-mini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    libretranslate_url: str = "http://localhost:5000"

    tts_provider: str = "edge_tts"
    elevenlabs_api_key: str = ""
    elevenlabs_default_voice_id: str = "21m00Tcm4TlvDq8ikWAM"
    azure_speech_key: str = ""
    azure_speech_region: str = ""

    # Monitoring & Rate limiting
    sentry_dsn: str = ""
    prometheus_enabled: bool = True
    metrics_token: str = ""
    log_level: str = "INFO"
    rate_limit_requests_per_minute: int = 120

    # Admin bootstrap (used in production instead of auto-promoting the first registrant)
    bootstrap_admin_email: str = ""

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip().rstrip("/") for o in self.cors_origins.split(",") if o.strip()]

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def normalized_database_url(self) -> str:
        url = self.database_url
        if url.startswith("postgres://"):
            return url.replace("postgres://", "postgresql+psycopg://", 1)
        if url.startswith("postgresql://"):
            return url.replace("postgresql://", "postgresql+psycopg://", 1)
        return url

    def validate_production_settings(self) -> None:
        if self.app_env.lower() != "production":
            return
        insecure_defaults = {
            "dev-only-change-me-in-production-cinedub-ai-secret-key-2026",
            "change-me-to-a-long-random-secret-key-at-least-32-chars",
            "",
        }
        if self.debug:
            raise RuntimeError("DEBUG must be false when APP_ENV=production.")
        if self.secret_key in insecure_defaults or len(self.secret_key) < 32:
            raise RuntimeError(
                "SECRET_KEY must be set to a unique random value of at least 32 characters in production."
            )

    def ensure_dirs(self) -> None:
        Path(self.local_storage_dir).mkdir(parents=True, exist_ok=True)
        Path(self.temp_work_dir).mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_dirs()
    return settings
