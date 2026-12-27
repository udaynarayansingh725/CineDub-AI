"""Base interfaces for modular AI providers."""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass
class TranscriptSegment:
    start_time: float
    end_time: float
    text: str
    speaker_label: Optional[str] = None
    emotion: Optional[str] = None


@dataclass
class TranscriptResult:
    language: str
    segments: list[TranscriptSegment]
    provider_name: str


class STTProvider(ABC):
    name: str

    @abstractmethod
    def transcribe(self, audio_path: Path, language_hint: Optional[str] = None) -> TranscriptResult:
        raise NotImplementedError


class DiarizationProvider(ABC):
    name: str

    @abstractmethod
    def diarize(self, audio_path: Path, segments: list[TranscriptSegment]) -> list[TranscriptSegment]:
        raise NotImplementedError


class TranslationProvider(ABC):
    name: str

    @abstractmethod
    def translate_batch(
        self,
        texts: list[str],
        source_language: str,
        target_language: str,
        context: Optional[str] = None,
    ) -> list[str]:
        raise NotImplementedError


class TTSProvider(ABC):
    name: str

    @abstractmethod
    def synthesize(
        self,
        text: str,
        output_path: Path,
        language_code: str,
        voice_id: Optional[str] = None,
        gender: str = "neutral",
        speed: float = 1.0,
    ) -> Path:
        raise NotImplementedError
