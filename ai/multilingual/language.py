"""Language detection tuned for English, Uzbek (Latin/Cyrillic), and Russian."""

from __future__ import annotations

import re

_CYRILLIC_RE = re.compile(r"[а-яА-ЯёЁ]")
_UZ_CYRILLIC_SPECIAL_RE = re.compile(r"[ўқғҳЎҚҒҲ]")
_UZ_LATIN_MARKERS = (
    "o'", "o‘", "g'", "g‘", "sh", "ch", "uchun", "bilan", "bo'yicha",
    "bo‘yicha", "hujjat", "xulosa", "tahlil", "o'zbek", "o‘zbek", "hisobot",
)


def detect_language(text: str) -> str:
    """Detect primary language among 'en', 'uz', and 'ru' (fallback: 'en')."""
    sample = text[:3000].strip()
    if not sample:
        return "en"

    lower = sample.lower()

    # Check Cyrillic script first (Russian vs Uzbek Cyrillic)
    cyr_count = len(_CYRILLIC_RE.findall(sample))
    if cyr_count > max(10, len(sample) * 0.2):
        if _UZ_CYRILLIC_SPECIAL_RE.search(sample):
            return "uz"
        return "ru"

    # Uzbek Latin heuristics (langdetect often misclassifies Uzbek Latin as Turkish/Indonesian)
    uz_hits = sum(1 for marker in _UZ_LATIN_MARKERS if marker in lower)
    if uz_hits >= 2:
        return "uz"

    try:
        from langdetect import LangDetectException, detect

        lang = detect(sample)
        if lang in {"en", "uz", "ru"}:
            return lang
    except (ImportError, LangDetectException):
        return "en"

    return "en"
