"""Speech-to-text providers: faster-whisper (local) and OpenAI Whisper API."""
from pathlib import Path
from typing import Optional

import httpx

from app.config import get_settings
from app.providers.base import STTProvider, TranscriptResult, TranscriptSegment

settings = get_settings()


class FasterWhisperProvider(STTProvider):
    name = "faster_whisper"

    def __init__(self):
        self._model = None

    def _get_model(self):
        if self._model is None:
            try:
                from faster_whisper import WhisperModel
            except ImportError as exc:
                raise RuntimeError(
                    "faster-whisper is not installed. Run `pip install faster-whisper` "
                    "or configure STT_PROVIDER=openai_whisper with OPENAI_API_KEY."
                ) from exc
            self._model = WhisperModel(
                settings.whisper_model,
                device=settings.whisper_device,
                compute_type=settings.whisper_compute_type,
            )
        return self._model

    def transcribe(self, audio_path: Path, language_hint: Optional[str] = None) -> TranscriptResult:
        model = self._get_model()
        segments_iter, info = model.transcribe(
            str(audio_path),
            language=language_hint or None,
            vad_filter=True,
            beam_size=5,
        )
        segments = [
            TranscriptSegment(
                start_time=round(float(seg.start), 3),
                end_time=round(float(seg.end), 3),
                text=seg.text.strip(),
            )
            for seg in segments_iter
            if seg.text and seg.text.strip()
        ]
        return TranscriptResult(
            language=getattr(info, "language", language_hint or "en"),
            segments=segments,
            provider_name=f"{self.name}:{settings.whisper_model}",
        )


class OpenAIWhisperProvider(STTProvider):
    name = "openai_whisper"

    def transcribe(self, audio_path: Path, language_hint: Optional[str] = None) -> TranscriptResult:
        if not settings.openai_api_key:
            raise RuntimeError(
                "OPENAI_API_KEY is required when STT_PROVIDER=openai_whisper."
            )
        url = f"{settings.openai_base_url.rstrip('/')}/audio/transcriptions"
        headers = {"Authorization": f"Bearer {settings.openai_api_key}"}
        data = {
            "model": "whisper-1",
            "response_format": "verbose_json",
        }
        if language_hint:
            data["language"] = language_hint

        with open(audio_path, "rb") as f:
            files = {"file": (audio_path.name, f, "audio/wav")}
            resp = httpx.post(url, headers=headers, data=data, files=files, timeout=300.0)
        if resp.status_code >= 400:
            raise RuntimeError(f"OpenAI Whisper API error ({resp.status_code}): {resp.text[:500]}")
        payload = resp.json()
        raw_segments = payload.get("segments", [])
        segments = [
            TranscriptSegment(
                start_time=round(float(s["start"]), 3),
                end_time=round(float(s["end"]), 3),
                text=str(s["text"]).strip(),
            )
            for s in raw_segments
            if str(s.get("text", "")).strip()
        ]
        if not segments and payload.get("text", "").strip():
            segments.append(TranscriptSegment(start_time=0.0, end_time=10.0, text=payload["text"].strip()))
        return TranscriptResult(
            language=payload.get("language", language_hint or "en"),
            segments=segments,
            provider_name="openai_whisper:whisper-1",
        )


def get_stt_provider() -> STTProvider:
    if settings.stt_provider == "openai_whisper":
        return OpenAIWhisperProvider()
    return FasterWhisperProvider()
