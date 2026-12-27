"""Speaker diarization providers: pyannote.audio and acoustic turn-taking fallback."""
from pathlib import Path

from app.config import get_settings
from app.providers.base import DiarizationProvider, TranscriptSegment

settings = get_settings()


class PyannoteDiarizationProvider(DiarizationProvider):
    name = "pyannote"

    def __init__(self):
        self._pipeline = None

    def _get_pipeline(self):
        if self._pipeline is None:
            if not settings.huggingface_token:
                raise RuntimeError("HUGGINGFACE_TOKEN is required for pyannote.audio diarization.")
            try:
                from pyannote.audio import Pipeline
            except ImportError as exc:
                raise RuntimeError(
                    "pyannote.audio is not installed. Run `pip install pyannote.audio` "
                    "or set DIARIZATION_PROVIDER=acoustic."
                ) from exc
            self._pipeline = Pipeline.from_pretrained(
                "pyannote/speaker-diarization-3.1",
                use_auth_token=settings.huggingface_token,
            )
        return self._pipeline

    def diarize(self, audio_path: Path, segments: list[TranscriptSegment]) -> list[TranscriptSegment]:
        pipeline = self._get_pipeline()
        diarization = pipeline(str(audio_path))
        turns = []
        for turn, _, speaker in diarization.itertracks(yield_label=True):
            turns.append((float(turn.start), float(turn.end), str(speaker)))

        for seg in segments:
            best_speaker = "SPEAKER_00"
            best_overlap = 0.0
            for t_start, t_end, spk in turns:
                overlap = max(0.0, min(seg.end_time, t_end) - max(seg.start_time, t_start))
                if overlap > best_overlap:
                    best_overlap = overlap
                    best_speaker = spk
            seg.speaker_label = best_speaker
        return segments


class AcousticPauseDiarizationProvider(DiarizationProvider):
    """Lightweight pause-based speaker turn estimator used when pyannote/GPU is unavailable."""
    name = "acoustic_pause_estimator"

    def diarize(self, audio_path: Path, segments: list[TranscriptSegment]) -> list[TranscriptSegment]:
        if not segments:
            return segments
        speaker_idx = 0
        prev_end = segments[0].start_time
        for seg in segments:
            gap = seg.start_time - prev_end
            if gap > 1.8:
                speaker_idx = (speaker_idx + 1) % 3
            seg.speaker_label = f"SPEAKER_{speaker_idx:02d}"
            prev_end = seg.end_time
        return segments


def get_diarization_provider() -> DiarizationProvider:
    if settings.diarization_provider == "pyannote" and settings.huggingface_token:
        return PyannoteDiarizationProvider()
    return AcousticPauseDiarizationProvider()
