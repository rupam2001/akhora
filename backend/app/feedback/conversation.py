"""What has been said so far in a live session, and how it was said. Kept in memory only."""

from __future__ import annotations

import base64
from collections import Counter

import numpy as np

from app.feedback import scores
from app.feedback.speech import SpeechMeter, count_fillers, count_words

SNAPSHOT = "speech_to_speech.input_audio_transcription.snapshot"


class Conversation:
    def __init__(self) -> None:
        self.meter = SpeechMeter()
        self.turns: dict[str, tuple[str, str]] = {}  # item id -> (user or partner, text)
        self.ratings: dict[str, tuple[float, float]] = {}
        self.cut_short: set[str] = set()
        self._live_text = ""

    @classmethod
    def restore(cls, turns: list[dict], speech: dict) -> Conversation:
        """Rebuild a saved conversation, enough to write its report."""
        conversation = cls()
        for index, turn in enumerate(turns):
            conversation._put(str(index), turn["speaker"], turn["text"])
        conversation.meter.speaking_s = speech["speaking_s"]
        conversation.meter.pauses = list(speech["pauses"])
        return conversation

    def saved_turns(self) -> list[dict]:
        return [
            {"speaker": speaker, "text": text, "interrupted": item in self.cut_short}
            for item, (speaker, text) in self.turns.items()
        ]

    def saved_speech(self) -> dict:
        return {"speaking_s": self.meter.speaking_s, "pauses": self.meter.pauses}

    def hear(self, audio: str) -> None:
        samples = np.frombuffer(base64.b64decode(audio), dtype=np.int16) / 32768
        for start in range(0, len(samples) - 319, 320):
            self.meter.feed(float(np.sqrt(np.mean(samples[start : start + 320] ** 2))))

    def follow(self, event: dict) -> None:
        """Update the transcript from an engine event."""
        kind, item = event["type"], event.get("item_id")
        if kind == SNAPSHOT:
            self._live_text = event.get("transcript") or ""
        elif kind == "conversation.item.input_audio_transcription.completed":
            self._live_text = ""
            self._put(item, "user", event.get("transcript") or "")
        elif kind == "response.output_audio_transcript.done":
            self._put(item, "partner", event.get("transcript") or "")
        elif kind == "conversation.item.retrieved" and self.turns.get(event["item"]["id"], ("",))[0] == "partner":
            # After an interruption: only the words that were heard.
            content = event["item"].get("content") or []
            self.cut_short.add(event["item"]["id"])
            self._put(event["item"]["id"], "partner", "".join(part.get("transcript") or "" for part in content))

    def finish(self) -> None:
        """Keep the words of an answer that was still being spoken when the session ended."""
        self._put("last", "user", self._live_text)
        self._live_text = ""

    def _put(self, item: str, speaker: str, text: str) -> None:
        if text.strip():
            self.turns[item] = (speaker, text.strip())
        else:
            self.turns.pop(item, None)

    def user_texts(self) -> list[str]:
        return [text for speaker, text in self.turns.values() if speaker == "user"]

    def transcript(self, partner: str) -> str:
        return "\n".join(f"{'User' if speaker == 'user' else partner}: {text}" for speaker, text in self.turns.values())

    def unrated_answer(self) -> tuple[str, str, str] | None:
        """The newest reply worth rating, as (id, question, answer)."""
        asked = ""
        latest = None
        for item, (speaker, text) in self.turns.items():
            if speaker == "partner":
                asked = text
            elif count_words(text) >= 4:
                latest = (item, asked, text)
        return latest if latest and latest[0] not in self.ratings else None

    def delivery(self) -> dict:
        texts = [*self.user_texts(), self._live_text]
        words = sum(map(count_words, texts))
        fillers = sum(map(count_fillers, texts), Counter())
        return {
            "words": words,
            "wpm": scores.words_per_minute(words, self.meter.speaking_s),
            "speaking_s": round(self.meter.speaking_s),
            "pauses": len(self.meter.pauses),
            "longest_pause_s": round(max(self.meter.pauses, default=0), 1),
            "fillers": sum(fillers.values()),
            "filler_words": dict(fillers.most_common(4)),
        }

    def delivery_scores(self) -> dict[str, int | None]:
        facts = self.delivery()
        if facts["wpm"] is None:
            return {"pace": None, "flow": None, "fillers": None}
        return {
            "pace": scores.pace_score(facts["wpm"]),
            "flow": scores.flow_score(facts["pauses"], self.meter.speaking_s),
            "fillers": scores.filler_score(facts["fillers"], facts["words"]),
        }

    def live_score(self) -> dict:
        rated = list(self.ratings.values())
        parts = {
            "answers": round(sum(answer for answer, _ in rated) / len(rated) * 10) if rated else None,
            "grammar": round(sum(grammar for _, grammar in rated) / len(rated) * 10) if rated else None,
            **self.delivery_scores(),
        }
        return {"overall": scores.overall(parts), "parts": parts, "delivery": self.delivery()}
