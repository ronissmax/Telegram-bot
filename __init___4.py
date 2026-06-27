"""
Localization package — loads the correct language strings at runtime.
"""

from .en import STRINGS as EN_STRINGS
from .hi import STRINGS as HI_STRINGS

LANGUAGES: dict[str, dict] = {
    "en": EN_STRINGS,
    "hi": HI_STRINGS,
}


def get_strings(language: str) -> dict:
    """Return the string dictionary for *language*, falling back to English."""
    return LANGUAGES.get(language, EN_STRINGS)


def t(key: str, language: str = "en", **kwargs) -> str:
    """
    Translate *key* into *language*.

    Keyword arguments are used for string formatting.

    Example::

        t("welcome", language="hi", name="Arjun")
    """
    strings = get_strings(language)
    template = strings.get(key, EN_STRINGS.get(key, key))
    try:
        return template.format(**kwargs)
    except (KeyError, IndexError):
        return template
