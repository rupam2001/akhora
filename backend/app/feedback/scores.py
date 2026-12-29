"""Turn measurements and model ratings into scores from 0 to 100."""

from __future__ import annotations

WEIGHTS = {"answers": 0.4, "grammar": 0.2, "pace": 0.15, "flow": 0.15, "fillers": 0.1}

# Below this there is too little speech for a fair number.
MIN_WORDS = 8
MIN_SPEAKING_S = 3.0


def clamp(value: float) -> int:
    return round(max(0, min(100, value)))


def words_per_minute(words: int, speaking_s: float) -> int | None:
    if words < MIN_WORDS or speaking_s < MIN_SPEAKING_S:
        return None
    return round(words / speaking_s * 60)


def pace_score(wpm: int) -> int:
    """120 to 170 words a minute is comfortable to listen to."""
    if wpm < 120:
        return clamp(100 - (120 - wpm))
    return clamp(100 - max(0, wpm - 170) * 0.9)


def flow_score(pauses: int, speaking_s: float) -> int:
    return clamp(100 - 18 * pauses / max(0.5, speaking_s / 60))


def filler_score(fillers: int, words: int) -> int:
    return clamp(100 - 8 * fillers / max(40, words) * 100)


def grammar_score(mistakes: int, words: int) -> int:
    return clamp(100 - 7 * mistakes / max(60, words) * 100)


def overall(parts: dict[str, int | None]) -> int | None:
    """Weighted mean of what has been measured so far."""
    known = {name: value for name, value in parts.items() if value is not None}
    if not known:
        return None
    return clamp(sum(WEIGHTS[name] * value for name, value in known.items()) / sum(WEIGHTS[name] for name in known))
