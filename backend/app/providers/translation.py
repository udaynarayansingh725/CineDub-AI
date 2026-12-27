"""Translation providers: OpenAI-compatible LLM, Gemini API, and LibreTranslate."""
import json
from typing import Optional

import httpx

from app.config import get_settings
from app.providers.base import TranslationProvider

settings = get_settings()

LANGUAGE_NAMES = {
    "hi": "Hindi",
    "en": "English",
    "es": "Spanish",
    "fr": "French",
    "de": "German",
    "ja": "Japanese",
    "ko": "Korean",
    "zh": "Chinese (Simplified)",
    "ar": "Arabic",
    "pt": "Portuguese",
    "ru": "Russian",
    "it": "Italian",
}


class OpenAITranslationProvider(TranslationProvider):
    name = "openai"

    def translate_batch(
        self,
        texts: list[str],
        source_language: str,
        target_language: str,
        context: Optional[str] = None,
    ) -> list[str]:
        if not texts:
            return []
        if not settings.openai_api_key:
            raise RuntimeError(
                "OPENAI_API_KEY is required when TRANSLATION_PROVIDER=openai."
            )
        src_name = LANGUAGE_NAMES.get(source_language, source_language)
        tgt_name = LANGUAGE_NAMES.get(target_language, target_language)
        system_prompt = (
            f"You are an expert film dubbing translator. Translate movie dialogue lines from {src_name} to {tgt_name}. "
            "Preserve original meaning, character names, emotional tone, and concise spoken rhythm suitable for lip-sync dubbing. "
            "Return ONLY a JSON object with a single key \"translations\" containing an array of strings with the exact same length as the input."
        )
        user_payload = {
            "context": context or "",
            "lines": texts,
        }
        url = f"{settings.openai_base_url.rstrip('/')}/chat/completions"
        headers = {
            "Authorization": f"Bearer {settings.openai_api_key}",
            "Content-Type": "application/json",
        }
        body = {
            "model": settings.openai_translation_model,
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)},
            ],
        }
        resp = httpx.post(url, headers=headers, json=body, timeout=120.0)
        if resp.status_code >= 400:
            raise RuntimeError(f"OpenAI translation API error ({resp.status_code}): {resp.text[:500]}")
        content = resp.json()["choices"][0]["message"]["content"]
        parsed = json.loads(content)
        translations = parsed.get("translations", [])
        if len(translations) != len(texts):
            raise RuntimeError("Translation provider returned mismatched line count.")
        return [str(t).strip() for t in translations]


class GeminiTranslationProvider(TranslationProvider):
    name = "gemini"

    def translate_batch(
        self,
        texts: list[str],
        source_language: str,
        target_language: str,
        context: Optional[str] = None,
    ) -> list[str]:
        if not texts:
            return []
        if not settings.gemini_api_key:
            raise RuntimeError(
                "GEMINI_API_KEY is required when TRANSLATION_PROVIDER=gemini."
            )
        src_name = LANGUAGE_NAMES.get(source_language, source_language)
        tgt_name = LANGUAGE_NAMES.get(target_language, target_language)
        prompt = (
            f"Translate the following movie dialogue lines from {src_name} to {tgt_name} for professional dubbing. "
            "Preserve meaning, character names, emotion, and natural spoken length. "
            'Return ONLY valid JSON: {"translations": ["..."]}.\n\n'
            f"Context: {context or 'N/A'}\n"
            f"Lines: {json.dumps(texts, ensure_ascii=False)}"
        )
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_model}:generateContent"
        resp = httpx.post(
            url,
            params={"key": settings.gemini_api_key},
            json={
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2},
            },
            timeout=120.0,
        )
        if resp.status_code >= 400:
            raise RuntimeError(f"Gemini translation API error ({resp.status_code}): {resp.text[:500]}")
        raw = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
        parsed = json.loads(raw)
        translations = parsed.get("translations", [])
        if len(translations) != len(texts):
            raise RuntimeError("Gemini returned mismatched translation line count.")
        return [str(t).strip() for t in translations]


class LibreTranslateProvider(TranslationProvider):
    name = "libretranslate"

    def translate_batch(
        self,
        texts: list[str],
        source_language: str,
        target_language: str,
        context: Optional[str] = None,
    ) -> list[str]:
        results: list[str] = []
        url = f"{settings.libretranslate_url.rstrip('/')}/translate"
        for text in texts:
            resp = httpx.post(
                url,
                json={
                    "q": text,
                    "source": source_language or "auto",
                    "target": target_language,
                    "format": "text",
                },
                timeout=60.0,
            )
            if resp.status_code >= 400:
                raise RuntimeError(f"LibreTranslate error ({resp.status_code}): {resp.text[:300]}")
            results.append(str(resp.json().get("translatedText", text)).strip())
        return results


def get_translation_provider() -> TranslationProvider:
    if settings.translation_provider == "gemini":
        return GeminiTranslationProvider()
    if settings.translation_provider == "libretranslate":
        return LibreTranslateProvider()
    return OpenAITranslationProvider()
