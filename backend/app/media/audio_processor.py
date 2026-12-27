"""Audio extraction, chunking, optional Demucs separation, mixing & validation."""
from dataclasses import dataclass
from pathlib import Path
import re
import shutil
import subprocess
from typing import Any

from app.config import get_settings

settings = get_settings()


@dataclass
class AudioChunk:
    index: int
    start_time: float
    end_time: float
    effective_start: float
    effective_end: float
    wav_path: Path


def extract_full_audio(source_video: Path, output_wav: Path, sample_rate: int = 48000, channels: int = 2) -> Path:
    """Extract audio stream without modifying the source video."""
    output_wav.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        settings.ffmpeg_binary,
        "-y",
        "-i", str(source_video),
        "-vn",
        "-acodec", "pcm_s16le",
        "-ar", str(sample_rate),
        "-ac", str(channels),
        str(output_wav),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg audio extraction failed: {proc.stderr[-1000:]}")
    return output_wav


def split_audio_into_chunks(
    source_wav: Path,
    chunks_dir: Path,
    total_duration: float,
    chunk_duration: int | None = None,
    overlap_seconds: int | None = None,
) -> list[AudioChunk]:
    """Split a long audio file into overlapping 16kHz mono chunks for ASR."""
    chunks_dir.mkdir(parents=True, exist_ok=True)
    cd = chunk_duration or settings.chunk_duration_seconds
    ov = overlap_seconds if overlap_seconds is not None else settings.chunk_overlap_seconds

    chunks: list[AudioChunk] = []
    idx = 0
    cursor = 0.0
    if total_duration <= 0:
        total_duration = 1.0

    while cursor < total_duration:
        eff_start = cursor
        eff_end = min(cursor + cd, total_duration)
        win_start = max(0.0, eff_start - (ov if idx > 0 else 0.0))
        win_end = min(total_duration, eff_end + ov)
        out_path = chunks_dir / f"chunk_{idx:04d}.wav"

        cmd = [
            settings.ffmpeg_binary,
            "-y",
            "-ss", f"{win_start:.3f}",
            "-to", f"{win_end:.3f}",
            "-i", str(source_wav),
            "-acodec", "pcm_s16le",
            "-ar", "16000",
            "-ac", "1",
            str(out_path),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            raise RuntimeError(f"Failed creating audio chunk {idx}: {proc.stderr[-800:]}")

        chunks.append(
            AudioChunk(
                index=idx,
                start_time=win_start,
                end_time=win_end,
                effective_start=eff_start,
                effective_end=eff_end,
                wav_path=out_path,
            )
        )
        idx += 1
        cursor = eff_end
    return chunks


def separate_background_audio(
    source_wav: Path,
    work_dir: Path,
    use_demucs: bool = False,
) -> tuple[Path, str]:
    """Preserve background music/SFX using Demucs if enabled & available, else FFmpeg fallback.

    Note: AI audio separation is never completely lossless.
    """
    bg_path = work_dir / "background_bed.wav"
    if use_demucs and shutil.which("demucs"):
        sep_out = work_dir / "demucs_out"
        sep_out.mkdir(parents=True, exist_ok=True)
        cmd = [
            "demucs",
            "--two-stems=vocals",
            "-n", settings.demucs_model,
            "-o", str(sep_out),
            str(source_wav),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if proc.returncode == 0:
            no_vocals = list(sep_out.rglob("no_vocals.wav"))
            if no_vocals:
                shutil.copy2(no_vocals[0], bg_path)
                return bg_path, f"demucs:{settings.demucs_model}"

    # FFmpeg center-channel attenuation / low-level bed fallback (attenuates dialogue region while preserving ambience)
    cmd = [
        settings.ffmpeg_binary,
        "-y",
        "-i", str(source_wav),
        "-af", "stereotools=mlev=0.35:slev=1.0,highpass=f=45,lowpass=f=16000,volume=0.45",
        "-acodec", "pcm_s16le",
        "-ar", "48000",
        "-ac", "2",
        str(bg_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        shutil.copy2(source_wav, bg_path)
        return bg_path, "original_attenuated_fallback"
    return bg_path, "ffmpeg_center_attenuation"


def mix_dialogue_with_background(
    dialogue_wav: Path,
    background_wav: Path | None,
    output_wav: Path,
    preserve_background: bool = True,
) -> Path:
    """Mix dubbed dialogue with preserved background bed + EBU R128 loudness normalization."""
    output_wav.parent.mkdir(parents=True, exist_ok=True)
    if preserve_background and background_wav and background_wav.exists():
        cmd = [
            settings.ffmpeg_binary,
            "-y",
            "-i", str(dialogue_wav),
            "-i", str(background_wav),
            "-filter_complex",
            "[0:a]volume=1.15,highpass=f=70,afftdn=nf=-25[dlg];"
            "[1:a]volume=0.55[bg];"
            "[dlg][bg]amix=inputs=2:duration=first:dropout_transition=2,loudnorm=I=-16:TP=-1.5:LRA=11[out]",
            "-map", "[out]",
            "-acodec", "pcm_s16le",
            "-ar", "48000",
            "-ac", "2",
            str(output_wav),
        ]
    else:
        cmd = [
            settings.ffmpeg_binary,
            "-y",
            "-i", str(dialogue_wav),
            "-af", "highpass=f=70,afftdn=nf=-25,loudnorm=I=-16:TP=-1.5:LRA=11",
            "-acodec", "pcm_s16le",
            "-ar", "48000",
            "-ac", "2",
            str(output_wav),
        ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg audio mixing failed: {proc.stderr[-1000:]}")
    return output_wav


def check_audio_clipping(audio_wav: Path) -> dict[str, Any]:
    """Run FFmpeg astats to check peak levels and detect potential clipping."""
    cmd = [
        settings.ffmpeg_binary,
        "-i", str(audio_wav),
        "-af", "astats=metadata=1:reset=1",
        "-f", "null",
        "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    stderr = proc.stderr or ""
    peak_match = re.findall(r"Peak level dB:\s*(-?\d+(?:\.\d+)?)", stderr)
    peak_db = float(peak_match[-1]) if peak_match else None
    clipping_detected = peak_db is not None and peak_db >= -0.1
    return {
        "peak_db": peak_db,
        "clipping_detected": clipping_detected,
    }
