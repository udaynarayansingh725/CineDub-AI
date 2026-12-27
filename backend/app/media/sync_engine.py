"""Dialogue audio synchronization and timeline assembly using FFmpeg."""
from pathlib import Path
import subprocess

from app.config import get_settings
from app.media.ffprobe_inspector import inspect_media

settings = get_settings()


def _build_atempo_chain(factor: float) -> str:
    """FFmpeg atempo supports 0.5..2.0 per filter; chain if outside bounds."""
    clamped = max(0.75, min(1.45, factor))
    if 0.5 <= clamped <= 2.0:
        return f"atempo={clamped:.4f}"
    return "atempo=1.0"


def fit_segment_to_duration(
    segment_audio: Path,
    target_duration: float,
    output_wav: Path,
    speech_speed: float = 1.0,
) -> Path:
    """Time-stretch/trim/pad a synthesized dialogue clip to fit its slot smoothly."""
    output_wav.parent.mkdir(parents=True, exist_ok=True)
    meta = inspect_media(segment_audio)
    actual = meta.duration_seconds or 0.1
    slot = max(0.2, target_duration)

    ratio = (actual / slot) * speech_speed
    # Only stretch gently if translated speech is noticeably longer/shorter
    if 0.92 <= ratio <= 1.08:
        tempo = speech_speed
    else:
        tempo = max(0.80, min(1.38, ratio))

    atempo_filter = _build_atempo_chain(tempo)
    cmd = [
        settings.ffmpeg_binary,
        "-y",
        "-i", str(segment_audio),
        "-af", f"{atempo_filter},apad=whole_dur={slot:.3f}",
        "-t", f"{slot:.3f}",
        "-acodec", "pcm_s16le",
        "-ar", "48000",
        "-ac", "2",
        str(output_wav),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"Failed fitting segment audio: {proc.stderr[-600:]}")
    return output_wav


def assemble_timeline_audio(
    positioned_clips: list[tuple[float, Path]],
    total_duration: float,
    output_wav: Path,
) -> Path:
    """Assemble timestamped dialogue clips onto a silent master timeline without loading PCM into RAM."""
    output_wav.parent.mkdir(parents=True, exist_ok=True)
    dur = max(1.0, total_duration)

    if not positioned_clips:
        cmd = [
            settings.ffmpeg_binary,
            "-y",
            "-f", "lavfi",
            "-i", "anullsrc=r=48000:cl=stereo",
            "-t", f"{dur:.3f}",
            "-acodec", "pcm_s16le",
            str(output_wav),
        ]
        subprocess.run(cmd, capture_output=True, text=True, check=True)
        return output_wav

    # Build in batches of up to 24 clips to keep FFmpeg filtergraphs small & bounded
    batch_size = 24
    batch_outputs: list[Path] = []
    temp_dir = output_wav.parent / "_timeline_batches"
    temp_dir.mkdir(parents=True, exist_ok=True)

    for b_idx in range(0, len(positioned_clips), batch_size):
        batch = positioned_clips[b_idx : b_idx + batch_size]
        batch_out = temp_dir / f"batch_{b_idx // batch_size:03d}.wav"
        cmd = [settings.ffmpeg_binary, "-y", "-f", "lavfi", "-t", f"{dur:.3f}", "-i", "anullsrc=r=48000:cl=stereo"]
        filter_parts = []
        mix_labels = ["[0:a]"]
        for i, (start_s, clip_path) in enumerate(batch, start=1):
            cmd.extend(["-i", str(clip_path)])
            delay_ms = max(0, int(start_s * 1000))
            filter_parts.append(f"[{i}:a]adelay={delay_ms}|{delay_ms}[c{i}]")
            mix_labels.append(f"[c{i}]")
        inputs_count = len(mix_labels)
        filter_parts.append(
            f"{''.join(mix_labels)}amix=inputs={inputs_count}:normalize=0:duration=first[out]"
        )
        cmd.extend([
            "-filter_complex", ";".join(filter_parts),
            "-map", "[out]",
            "-acodec", "pcm_s16le",
            "-ar", "48000",
            "-ac", "2",
            str(batch_out),
        ])
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            raise RuntimeError(f"Timeline batch assembly failed: {proc.stderr[-800:]}")
        batch_outputs.append(batch_out)

    if len(batch_outputs) == 1:
        batch_outputs[0].replace(output_wav)
        return output_wav

    cmd = [settings.ffmpeg_binary, "-y"]
    labels = []
    for i, bp in enumerate(batch_outputs):
        cmd.extend(["-i", str(bp)])
        labels.append(f"[{i}:a]")
    cmd.extend([
        "-filter_complex",
        f"{''.join(labels)}amix=inputs={len(batch_outputs)}:normalize=0:duration=longest[out]",
        "-map", "[out]",
        "-acodec", "pcm_s16le",
        "-ar", "48000",
        "-ac", "2",
        str(output_wav),
    ])
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"Timeline final merge failed: {proc.stderr[-800:]}")
    return output_wav
