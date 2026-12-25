"""Deterministic cleanup for UTF-8 text returned by providers and accepted by the API."""
import re
import unicodedata


_MOJIBAKE_MARKERS = ("Ã", "Â", "â€", "ðŸ", "ï¸")
_BROKEN_EMOJI_SEQUENCE = re.compile(r"(?:â[»º]|ï¸|ð[±-ÿ])", re.IGNORECASE)
_BROKEN_LEADING_WORD = re.compile(
    r"\bâ(?=(?:they|this|that|these|those|the|you|your|we|our|it)\b)",
    re.IGNORECASE,
)
_CONTROL_CHARACTERS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\u200b\ufeff]")


def normalize_text(value: str) -> str:
    """Repair common UTF-8-as-legacy-encoding artifacts without altering valid Unicode."""
    text = unicodedata.normalize("NFC", value)
    for _ in range(2):
        if not any(marker in text for marker in _MOJIBAKE_MARKERS):
            break
        repaired = None
        for encoding in ("cp1252", "latin-1"):
            try:
                candidate = text.encode(encoding).decode("utf-8")
            except (UnicodeEncodeError, UnicodeDecodeError):
                continue
            if sum(text.count(marker) for marker in _MOJIBAKE_MARKERS) > sum(
                candidate.count(marker) for marker in _MOJIBAKE_MARKERS
            ):
                repaired = candidate
                break
        if repaired is None:
            break
        text = unicodedata.normalize("NFC", repaired)

    text = _BROKEN_EMOJI_SEQUENCE.sub("", text)
    text = _BROKEN_LEADING_WORD.sub("", text)
    text = _CONTROL_CHARACTERS.sub("", text)
    return unicodedata.normalize("NFC", text)


def normalize_strings(value):
    if isinstance(value, str):
        return normalize_text(value)
    if isinstance(value, list):
        return [normalize_strings(item) for item in value]
    if isinstance(value, dict):
        return {key: normalize_strings(item) for key, item in value.items()}
    return value
