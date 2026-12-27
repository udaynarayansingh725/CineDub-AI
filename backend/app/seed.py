"""Seed default supported languages and voice profiles."""
from sqlalchemy.orm import Session

from app.models import Language, VoiceProfile

DEFAULT_LANGUAGES = [
    ("hi", "Hindi", "हिन्दी", "hi-IN-MadhurNeural", "hi-IN-SwaraNeural"),
    ("en", "English", "English", "en-US-GuyNeural", "en-US-AriaNeural"),
    ("es", "Spanish", "Español", "es-ES-AlvaroNeural", "es-ES-ElviraNeural"),
    ("fr", "French", "Français", "fr-FR-HenriNeural", "fr-FR-DeniseNeural"),
    ("de", "German", "Deutsch", "de-DE-ConradNeural", "de-DE-KatjaNeural"),
    ("ja", "Japanese", "日本語", "ja-JP-KeitaNeural", "ja-JP-NanamiNeural"),
    ("ko", "Korean", "한국어", "ko-KR-InJoonNeural", "ko-KR-SunHiNeural"),
    ("zh", "Chinese", "中文", "zh-CN-YunxiNeural", "zh-CN-XiaoxiaoNeural"),
    ("ar", "Arabic", "العربية", "ar-SA-HamedNeural", "ar-SA-ZariyahNeural"),
    ("pt", "Portuguese", "Português", "pt-BR-AntonioNeural", "pt-BR-FranciscaNeural"),
    ("ru", "Russian", "Русский", "ru-RU-DmitryNeural", "ru-RU-SvetlanaNeural"),
    ("it", "Italian", "Italiano", "it-IT-DiegoNeural", "it-IT-ElsaNeural"),
]


def seed_languages_and_voices(db: Session) -> None:
    """Idempotently seed supported languages and default neural voice profiles."""
    for code, name, native_name, male_voice, female_voice in DEFAULT_LANGUAGES:
        lang = db.query(Language).filter(Language.code == code).first()
        if not lang:
            lang = Language(
                code=code,
                name=name,
                native_name=native_name,
                is_enabled=True,
                supports_tts=True,
                supports_stt=True,
                default_edge_voice_male=male_voice,
                default_edge_voice_female=female_voice,
            )
            db.add(lang)
            db.flush()

        existing_voices = {
            vp.provider_voice_id
            for vp in db.query(VoiceProfile).filter(VoiceProfile.language_id == lang.id).all()
        }
        if male_voice not in existing_voices:
            db.add(
                VoiceProfile(
                    language_id=lang.id,
                    provider="edge_tts",
                    provider_voice_id=male_voice,
                    name=f"{name} Cinematic Male",
                    gender="male",
                    style="cinematic",
                )
            )
        if female_voice not in existing_voices:
            db.add(
                VoiceProfile(
                    language_id=lang.id,
                    provider="edge_tts",
                    provider_voice_id=female_voice,
                    name=f"{name} Cinematic Female",
                    gender="female",
                    style="cinematic",
                )
            )
    db.commit()
