"""Measure how someone speaks: pace, long pauses and filler words. No model needed."""

from __future__ import annotations

import re
from collections import Counter

FRAME_S = 0.02
LONG_PAUSE_S = 1.2  # inside an answer
SLOW_START_S = 4.0  # before starting one: a moment to think is fine

FILLERS = re.compile(r"\b(u+m+|u+h+|e+r+m*|h+m+|you know|i mean|basically)\b|(?<=, )(like)(?=,)", re.IGNORECASE)


def count_words(text: str) -> int:
    return len(re.findall(r"[\w'’]+", text))


def count_fillers(text: str) -> Counter[str]:
    found: Counter[str] = Counter()
    for match in FILLERS.finditer(text):
        word = match[0].lower()
        found[re.sub(r"(.)\1+", r"\1", word) if len(set(word)) < 3 and " " not in word else word] += 1
    return found


class SpeechMeter:
    """Follows the microphone in 20 ms frames. Time is counted in frames, so pausing the app is not a pause."""

    def __init__(self) -> None:
        self.now = 0.0
        self.speaking_s = 0.0
        self.pauses: list[float] = []
        self.partner_speaking = True  # the partner opens
        self._noise = 0.002
        self._voiced = 0
        self._last_voice: float | None = None
        self._turn_began = 0.0

    def set_partner_speaking(self, speaking: bool) -> None:
        self.partner_speaking = speaking
        self._last_voice = None
        self._voiced = 0
        self._turn_began = self.now

    def feed(self, loudness: float) -> None:
        self.now += FRAME_S
        if self.partner_speaking:
            return
        # Follow the room's background level: down quickly, up slowly.
        rate = 0.2 if loudness < self._noise else 0.002
        self._noise += (loudness - self._noise) * rate
        if loudness < max(0.006, self._noise * 3):
            self._voiced = 0
            return
        self._voiced += 1
        if self._voiced < 3:  # a click is not speech
            return
        gap = self.now - (self._last_voice if self._last_voice is not None else self._turn_began)
        if self._last_voice is None:
            if gap >= SLOW_START_S:
                self.pauses.append(gap)
            self.speaking_s += 3 * FRAME_S
        elif gap >= LONG_PAUSE_S:
            self.pauses.append(gap)
        else:
            self.speaking_s += gap
        self._last_voice = self.now
