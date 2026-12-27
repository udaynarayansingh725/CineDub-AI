"""FFprobe stream inspector for extracting original video/audio metadata."""
from dataclasses import dataclass, asdict
import json
from pathlib import Path
import shutil
import subprocess
from typing import Any, Optional

from app.config import get_settings

settings = get_settings()


@dataclass
class MediaMetadata:
    container_format: Optional[str] = None
    duration_seconds: float = 0.0
    file_size_bytes: int = 0
    overall_bitrate: Optional[int] = None
    video_codec: Optional[str] = None
    video_profile: Optional[str] = None
    pixel_format: Optional[str] = None
    color_space: Optional[str] = None
    color_primaries: Optional[str] = None
    color_transfer: Optional[str] = None
    width: Optional[int] = None
    height: Optional[int] = None
    fps: Optional[float] = None
    fps_rational: Optional[str] = None
    aspect_ratio: Optional[str] = None
    video_bitrate: Optional[int] = None
    has_audio: bool = False
    audio_codec: Optional[str] = None
    audio_bitrate: Optional[int] = None
    audio_sample_rate: Optional[int] = None
    audio_channels: Optional[int] = None
    raw_probe: Optional[dict[str, Any]] = None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data.pop("raw_probe", None)
        return data


def is_binary_available(binary_name: str) -> bool:
    return shutil.which(binary_name) is not None or Path(binary_name).exists()


def _parse_rational_fps(rate_str: Optional[str]) -> Optional[float]:
    if not rate_str or rate_str in {"0/0", "N/A"}:
        return None
    if "/" in rate_str:
        num_s, den_s = rate_str.split("/", 1)
        try:
            num, den = float(num_s), float(den_s)
            if den == 0:
                return None
            return round(num / den, 3)
        except ValueError:
            return None
    try:
        return round(float(rate_str), 3)
    except ValueError:
        return None


def inspect_media(file_path: Path) -> MediaMetadata:
    """Inspect a media file using FFprobe without loading it into memory."""
    if not file_path.exists():
        raise FileNotFoundError(f"Media file not found: {file_path}")

    if not is_binary_available(settings.ffprobe_binary):
        raise RuntimeError(
            f"FFprobe binary '{settings.ffprobe_binary}' not found. "
            "Install FFmpeg/FFprobe and ensure it is on PATH or set FFPROBE_BINARY in .env."
        )

    cmd = [
        settings.ffprobe_binary,
        "-v", "error",
        "-print_format", "json",
        "-show_format",
        "-show_streams",
        str(file_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"FFprobe failed on {file_path.name}: {proc.stderr.strip()}")

    data = json.loads(proc.stdout or "{}")
    fmt = data.get("format", {})
    streams = data.get("streams", [])

    meta = MediaMetadata(
        container_format=fmt.get("format_name"),
        duration_seconds=float(fmt.get("duration") or 0.0),
        file_size_bytes=int(fmt.get("size") or file_path.stat().st_size),
        overall_bitrate=int(fmt["bit_rate"]) if fmt.get("bit_rate") else None,
        raw_probe=data,
    )

    video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

    if video_stream:
        fps_rat = video_stream.get("avg_frame_rate") or video_stream.get("r_frame_rate")
        if fps_rat == "0/0":
            fps_rat = video_stream.get("r_frame_rate")
        meta.video_codec = video_stream.get("codec_name")
        meta.video_profile = video_stream.get("profile")
        meta.pixel_format = video_stream.get("pix_fmt")
        meta.color_space = video_stream.get("color_space")
        meta.color_primaries = video_stream.get("color_primaries")
        meta.color_transfer = video_stream.get("color_transfer")
        meta.width = int(video_stream["width"]) if video_stream.get("width") else None
        meta.height = int(video_stream["height"]) if video_stream.get("height") else None
        meta.fps_rational = fps_rat
        meta.fps = _parse_rational_fps(fps_rat)
        meta.aspect_ratio = video_stream.get("display_aspect_ratio") or (
            f"{meta.width}:{meta.height}" if meta.width and meta.height else None
        )
        meta.video_bitrate = int(video_stream["bit_rate"]) if video_stream.get("bit_rate") else None

    if audio_stream:
        meta.has_audio = True
        meta.audio_codec = audio_stream.get("codec_name")
        meta.audio_bitrate = int(audio_stream["bit_rate"]) if audio_stream.get("bit_rate") else None
        meta.audio_sample_rate = int(audio_stream["sample_rate"]) if audio_stream.get("sample_rate") else None
        meta.audio_channels = int(audio_stream["channels"]) if audio_stream.get("channels") else None

    return meta
