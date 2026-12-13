"""Tiny translation layer. English text is the key; Persian lives in translations_fa.py.

``t("Some text {n}", n=3)`` returns the text in the active language. A missing
translation falls back to English, so the UI never shows an empty string.
"""

from __future__ import annotations

from .translations_fa import FA

LANGUAGES = {"en": "English", "fa": "فارسی"}
RTL_LANGUAGES = {"fa"}

_lang = "en"


def set_language(code: str) -> None:
    global _lang
    _lang = code if code in LANGUAGES else "en"


def language() -> str:
    return _lang


def is_rtl() -> bool:
    return _lang in RTL_LANGUAGES


def t(key: str, **values) -> str:
    text = FA.get(key, key) if _lang == "fa" else key
    return text.format(**values) if values else text
