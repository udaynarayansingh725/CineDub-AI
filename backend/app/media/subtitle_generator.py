"""SRT and WebVTT subtitle generation from translated dialogue segments."""
from typing import Iterable


def _format_timestamp(seconds: float, vtt: bool = False) -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    hours, rem = divmod(ms_total, 3600000)
    minutes, rem = divmod(rem, 60000)
    secs, ms = divmod(rem, 1000)
    sep = "." if vtt else ","
    return f"{hours:02d}:{minutes:02d}:{secs:02d}{sep}{ms:03d}"


def generate_srt(segments: Iterable[dict]) -> str:
    lines: list[str] = []
    for idx, seg in enumerate(segments, start=1):
        start = _format_timestamp(float(seg["start_time"]), vtt=False)
        end = _format_timestamp(float(seg["end_time"]), vtt=False)
        text = (seg.get("translated_text") or seg.get("original_text") or "").strip()
        if not text:
            continue
        lines.append(str(idx))
        lines.append(f"{start} --> {end}")
        lines.append(text)
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def generate_vtt(segments: Iterable[dict]) -> str:
    lines: list[str] = ["WEBVTT", ""]
    for idx, seg in enumerate(segments, start=1):
        start = _format_timestamp(float(seg["start_time"]), vtt=True)
        end = _format_timestamp(float(seg["end_time"]), vtt=True)
        text = (seg.get("translated_text") or seg.get("original_text") or "").strip()
        if not text:
            continue
        lines.append(str(idx))
        lines.append(f"{start} --> {end}")
        lines.append(text)
        lines.append("")
    return "\n".join(lines).strip() + "\n"
