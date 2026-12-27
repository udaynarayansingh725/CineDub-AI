"""Text-to-speech providers: ElevenLabs, Azure Speech, and Edge Neural TTS."""
import asyncio
from pathlib import Path
from typing import Optional

import httpx

from app.config import get_settings
from app.providers.base import TTSProvider

settings = get_settings()

DEFAULT_EDGE_VOICES = {
    "hi": {"male": "hi-IN-MadhurNeural", "female": "hi-IN-SwaraNeural", "neutral": "hi-IN-SwaraNeural"},
    "en": {"male": "en-US-GuyNeural", "female": "en-US-AriaNeural", "neutral": "en-US-AriaNeural"},
    "es": {"male": "es-ES-AlvaroNeural", "female": "es-ES-ElviraNeural", "neutral": "es-ES-ElviraNeural"},
    "fr": {"male": "fr-FR-HenriNeural", "female": "fr-FR-DeniseNeural", "neutral": "fr-FR-DeniseNeural"},
    "de": {"male": "de-DE-ConradNeural", "female": "de-DE-KatjaNeural", "neutral": "de-DE-KatjaNeural"},
    "ja": {"male": "ja-JP-KeitaNeural", "female": "ja-JP-NanamiNeural", "neutral": "ja-JP-NanamiNeural"},
    "ko": {"male": "ko-KR-InJoonNeural", "female": "ko-KR-SunHiNeural", "neutral": "ko-KR-SunHiNeural"},
    "zh": {"male": "zh-CN-YunxiNeural", "female": "zh-CN-XiaoxiaoNeural", "neutral": "zh-CN-XiaoxiaoNeural"},
    "ar": {"male": "ar-SA-HamedNeural", "female": "ar-SA-ZariyahNeural", "neutral": "ar-SA-ZariyahNeural"},
    "pt": {"male": "pt-BR-AntonioNeural", "female": "pt-BR-FranciscaNeural", "neutral": "pt-BR-FranciscaNeural"},
    "ru": {"male": "ru-RU-DmitryNeural", "female": "ru-RU-SvetlanaNeural", "neutral": "ru-RU-SvetlanaNeural"},
    "it": {"male": "it-IT-DiegoNeural", "female": "it-IT-ElsaNeural", "neutral": "it-IT-ElsaNeural"},
}


class ElevenLabsTTSProvider(TTSProvider):
    name = "elevenlabs"

    def synthesize(
        self,
        text: str,
        output_path: Path,
        language_code: str,
        voice_id: Optional[str] = None,
        gender: str = "neutral",
        speed: float = 1.0,
    ) -> Path:
        if not settings.elevenlabs_api_key:
            raise RuntimeError("ELEVENLABS_API_KEY is required when TTS_PROVIDER=elevenlabs.")
        vid = voice_id or settings.elevenlabs_default_voice_id
        url = f"https://api.elevenlabs.io/v1/text-to-speech/{vid}"
        headers = {
            "xi-api-key": settings.elevenlabs_api_key,
            "Accept": "audio/mpeg",
            "Content-Type": "application/json",
        }
        body = {
            "text": text,
            "model_id": "eleven_multilingual_v2",
            "voice_settings": {
                "stability": 0.45,
                "similarity_boost": 0.75,
                "speed": max(0.7, min(1.2, speed)),
            },
        }
        output_path.parent.mkdir(parents=True, exist_ok=True)
        resp = httpx.post(url, headers=headers, json=body, timeout=120.0)
        if resp.status_code >= 400:
            raise RuntimeError(f"ElevenLabs TTS error ({resp.status_code}): {resp.text[:500]}")
        output_path.write_bytes(resp.content)
        return output_path


class AzureSpeechTTSProvider(TTSProvider):
    name = "azure"

    def synthesize(
        self,
        text: str,
        output_path: Path,
        language_code: str,
        voice_id: Optional[str] = None,
        gender: str = "neutral",
        speed: float = 1.0,
    ) -> Path:
        if not settings.azure_speech_key or not settings.azure_speech_region:
            raise RuntimeError("AZURE_SPEECH_KEY and AZURE_SPEECH_REGION are required when TTS_PROVIDER=azure.")
        voice = voice_id or DEFAULT_EDGE_VOICES.get(language_code, DEFAULT_EDGE_VOICES["en"]).get(gender, "en-US-AriaNeural")
        rate_pct = int(round((speed - 1.0) * 100))
        rate_str = f"{rate_pct:+d}%"
        ssml = (
            f'<speak version="1.0" xml:lang="{language_code}">'
            f'<voice name="{voice}"><prosody rate="{rate_str}">{text}</prosody></voice>'
            f"</speak>"
        )
        url = f"https://{settings.azure_speech_region}.tts.speech.microsoft.com/cognitiveservices/v1"
        headers = {
            "Ocp-Apim-Subscription-Key": settings.azure_speech_key,
            "Content-Type": "application/ssml+xml",
            "X-Microsoft-OutputFormat": "audio-24khz-96kbitrate-mono-mp3",
        }
        output_path.parent.mkdir(parents=True, exist_ok=True)
        resp = httpx.post(url, headers=headers, content=ssml.encode("utf-8"), timeout=120.0)
        if resp.status_code >= 400:
            raise RuntimeError(f"Azure Speech TTS error ({resp.status_code}): {resp.text[:500]}")
        output_path.write_bytes(resp.content)
        return output_path


class EdgeTTSProvider(TTSProvider):
    """Neural TTS via Microsoft Edge endpoints (requires `edge-tts` package & internet)."""
    name = "edge_tts"

    def synthesize(
        self,
        text: str,
        output_path: Path,
        language_code: str,
        voice_id: Optional[str] = None,
        gender: str = "neutral",
        speed: float = 1.0,
    ) -> Path:
        try:
            import edge_tts
        except ImportError as exc:
            raise RuntimeError(
                "edge-tts is not installed. Run `pip install edge-tts` "
                "or configure TTS_PROVIDER=elevenlabs/azure."
            ) from exc

        voices = DEFAULT_EDGE_VOICES.get(language_code, DEFAULT_EDGE_VOICES["en"])
        voice = voice_id or voices.get(gender, voices["neutral"])
        rate_pct = int(round((speed - 1.0) * 100))
        rate = f"{rate_pct:+d}%"
        output_path.parent.mkdir(parents=True, exist_ok=True)

        async def _run():
            comm = edge_tts.Communicate(text=text, voice=voice, rate=rate)
            await comm.save(str(output_path))

        asyncio.run(_run())
        return output_path


def get_tts_provider() -> TTSProvider:
    if settings.tts_provider == "elevenlabs":
        return ElevenLabsTTSProvider()
    if settings.tts_provider == "azure":
        return AzureSpeechTTSProvider()
    return EdgeTTSProvider()
