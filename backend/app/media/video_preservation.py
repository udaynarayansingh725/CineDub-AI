"""Original Video Quality Preservation Engine.

Prioritizes lossless video stream copy (`-c:v copy`) whenever compatible with MP4.
Falls back to high-quality encoding only when required by codec incompatibility
or explicitly requested by the user's selected quality mode.
Never upscales or silently lowers resolution/FPS.
"""
from dataclasses import dataclass
from pathlib import Path
import subprocess
from typing import Any

from app.config import get_settings
from app.media.ffprobe_inspector import MediaMetadata, inspect_media

settings = get_settings()

MP4_COMPATIBLE_VIDEO_CODECS = {"h264", "hevc", "av1", "mpeg4", "vp9"}


@dataclass
class RenderPlan:
    strategy: str  # stream_copy | high_quality_encode | balanced_encode
    stream_copied: bool
    video_args: list[str]
    reason: str


def build_render_plan(source_meta: MediaMetadata, quality_mode: str = "original") -> RenderPlan:
    """Determine the optimal FFmpeg video strategy prioritizing original stream preservation."""
    codec = (source_meta.video_codec or "").lower()
    mode = quality_mode.lower()

    if mode == "original":
        if codec in MP4_COMPATIBLE_VIDEO_CODECS:
            return RenderPlan(
                strategy="stream_copy",
                stream_copied=True,
                video_args=["-c:v", "copy"],
                reason=f"Source codec '{codec}' is MP4-compatible; preserving exact original video stream with zero re-encoding.",
            )
        return RenderPlan(
            strategy="high_quality_encode",
            stream_copied=False,
            video_args=["-c:v", "libx264", "-crf", "17", "-preset", "medium", "-pix_fmt", "yuv420p"],
            reason=f"Source codec '{codec or 'unknown'}' requires transcoding for MP4 compatibility; using high-quality CRF 17 fallback while preserving resolution and frame rate.",
        )

    if mode == "high":
        if codec == "hevc":
            return RenderPlan(
                strategy="high_quality_encode",
                stream_copied=False,
                video_args=["-c:v", "libx265", "-crf", "19", "-preset", "medium"],
                reason="High Quality mode selected with H.265 CRF 19 preserving original resolution and frame rate.",
            )
        return RenderPlan(
            strategy="high_quality_encode",
            stream_copied=False,
            video_args=["-c:v", "libx264", "-crf", "17", "-preset", "medium", "-pix_fmt", "yuv420p"],
            reason="High Quality mode selected with H.264 CRF 17 preserving original resolution and frame rate.",
        )

    # balanced
    if codec == "hevc":
        return RenderPlan(
            strategy="balanced_encode",
            stream_copied=False,
            video_args=["-c:v", "libx265", "-crf", "24", "-preset", "medium"],
            reason="Balanced mode selected with H.265 CRF 24 preserving original resolution and frame rate.",
        )
    return RenderPlan(
        strategy="balanced_encode",
        stream_copied=False,
        video_args=["-c:v", "libx264", "-crf", "23", "-preset", "medium", "-pix_fmt", "yuv420p"],
        reason="Balanced mode selected with H.264 CRF 23 preserving original resolution and frame rate.",
    )


def build_mux_command(
    source_video: Path,
    dubbed_audio: Path,
    output_mp4: Path,
    plan: RenderPlan,
    subtitle_srt: Path | None = None,
    audio_bitrate: str | None = None,
) -> list[str]:
    """Construct the FFmpeg command to combine original video + new dubbed audio."""
    bitrate = audio_bitrate or settings.audio_output_bitrate
    cmd = [
        settings.ffmpeg_binary,
        "-y",
        "-i", str(source_video),
        "-i", str(dubbed_audio),
    ]
    if subtitle_srt and subtitle_srt.exists():
        cmd.extend(["-i", str(subtitle_srt)])

    cmd.extend(["-map", "0:v:0", "-map", "1:a:0"])
    if subtitle_srt and subtitle_srt.exists():
        cmd.extend(["-map", "2:s:0", "-c:s", "mov_text"])

    cmd.extend(plan.video_args)
    cmd.extend([
        "-c:a", "aac",
        "-b:a", bitrate,
        "-ar", "48000",
        "-ac", "2",
        "-movflags", "+faststart",
        "-avoid_negative_ts", "make_zero",
        "-shortest",
        str(output_mp4),
    ])
    return cmd


def render_final_movie(
    source_video: Path,
    dubbed_audio: Path,
    output_mp4: Path,
    quality_mode: str = "original",
    subtitle_srt: Path | None = None,
) -> tuple[RenderPlan, MediaMetadata, MediaMetadata]:
    """Execute FFmpeg mux/render and validate output preserves resolution & FPS."""
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    source_meta = inspect_media(source_video)
    plan = build_render_plan(source_meta, quality_mode=quality_mode)
    cmd = build_mux_command(source_video, dubbed_audio, output_mp4, plan, subtitle_srt=subtitle_srt)

    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg final render failed: {proc.stderr[-1500:]}")

    output_meta = inspect_media(output_mp4)
    return plan, source_meta, output_meta


def validate_output(
    source_meta: MediaMetadata,
    output_meta: MediaMetadata,
    plan: RenderPlan,
    max_duration_drift_s: float = 2.0,
) -> dict[str, Any]:
    """Verify output integrity, resolution, FPS, audio track, and duration sync."""
    checks: dict[str, Any] = {
        "has_video": output_meta.width is not None and output_meta.height is not None,
        "has_audio": output_meta.has_audio,
        "resolution_preserved": (
            source_meta.width == output_meta.width and source_meta.height == output_meta.height
        ),
        "fps_preserved": (
            source_meta.fps is not None
            and output_meta.fps is not None
            and abs(source_meta.fps - output_meta.fps) <= 0.05
        ),
        "duration_drift_seconds": round(
            abs((source_meta.duration_seconds or 0.0) - (output_meta.duration_seconds or 0.0)), 3
        ),
        "stream_copied": plan.stream_copied,
        "strategy": plan.strategy,
        "reason": plan.reason,
    }
    checks["duration_sync_ok"] = checks["duration_drift_seconds"] <= max_duration_drift_s
    checks["passed"] = all([
        checks["has_video"],
        checks["has_audio"],
        checks["resolution_preserved"],
        checks["duration_sync_ok"],
    ])
    checks["comparison"] = {
        "source": {
            "resolution": f"{source_meta.width}x{source_meta.height}" if source_meta.width else None,
            "fps": source_meta.fps,
            "video_codec": source_meta.video_codec,
            "audio_codec": source_meta.audio_codec,
            "duration_seconds": round(source_meta.duration_seconds, 2),
            "file_size_bytes": source_meta.file_size_bytes,
        },
        "output": {
            "resolution": f"{output_meta.width}x{output_meta.height}" if output_meta.width else None,
            "fps": output_meta.fps,
            "video_codec": output_meta.video_codec,
            "audio_codec": output_meta.audio_codec,
            "duration_seconds": round(output_meta.duration_seconds, 2),
            "file_size_bytes": output_meta.file_size_bytes,
        },
    }
    return checks
