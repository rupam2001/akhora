"""Choose the language model for this computer: by memory first, then by how fast it really replies."""

from __future__ import annotations

import json
import logging
import os
import statistics
import time
from pathlib import Path

from app.models import Model

logger = logging.getLogger(__name__)

AUTO = "auto"
# Replies should start within 1.5 s (docs/BRD.md), and hearing and speaking take about 0.4 s of that.
TOO_SLOW_S = 1.1
MIN_TURNS = 3
# A real conversation is longer and shares the computer with speech recognition, so replies take about twice
# as long as the start-up check (measured with three models on an M5 Pro).
CHECK_TO_REAL = 2
# Another app may have been slowing the computer, so a slow model gets another chance later.
FORGET_AFTER_S = 14 * 24 * 3600


def memory_gb() -> int:
    return round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30)


class ModelChoice:
    """Remembers what the user picked and how fast each model has been on this computer."""

    def __init__(self, models: dict[str, Model], file: Path, memory: int) -> None:
        # Every language model in models.yaml says how much memory it needs. Smallest first.
        self.options = sorted((m for m in models.values() if m.min_memory_gb), key=lambda m: m.min_memory_gb)
        self.file = file
        self.memory = memory
        self.choice = AUTO
        self.speeds: dict[str, dict[str, float]] = {}
        try:
            saved = json.loads(file.read_text())
            if saved["choice"] in (AUTO, *self.roles):
                self.choice = saved["choice"]
            self.speeds = {
                role: {"seconds": float(speed["seconds"]), "at": float(speed["at"])}
                for role, speed in saved["speeds"].items()
                if role in self.roles
            }
        except FileNotFoundError:
            pass
        except (ValueError, KeyError, TypeError, AttributeError):
            logger.warning("The saved model choice could not be read, so it was reset")

    @property
    def roles(self) -> list[str]:
        return [model.role for model in self.options]

    def seconds(self, model: Model) -> float | None:
        speed = self.speeds.get(model.role)
        return speed["seconds"] if speed and time.time() - speed["at"] < FORGET_AFTER_S else None

    def fits(self, model: Model) -> bool:
        return model.min_memory_gb <= self.memory

    def slow(self, model: Model) -> bool:
        return (self.seconds(model) or 0) > TOO_SLOW_S

    def recommended(self) -> Model:
        """The largest model that fits and keeps up. The smallest when none does."""
        good = [model for model in self.options if self.fits(model) and not self.slow(model)]
        return good[-1] if good else self.options[0]

    def wanted(self) -> Model:
        if self.choice == AUTO:
            return self.recommended()
        return next(model for model in self.options if model.role == self.choice)

    def usable(self, installed: list[Model]) -> Model:
        """What to load now: never make someone wait for a download when a model is already here."""
        wanted = self.wanted()
        if wanted in installed or not installed:
            return wanted
        good = [model for model in installed if self.fits(model) and not self.slow(model)]
        return good[-1] if good else installed[0]

    def choose(self, choice: str) -> None:
        self.choice = choice
        self._save()

    def record(self, role: str, seconds: list[float]) -> None:
        """Keep the typical delay of a start-up check or a conversation."""
        self.speeds[role] = {"seconds": round(statistics.median(seconds), 2), "at": time.time()}
        self._save()

    def record_check(self, role: str, seconds: float) -> None:
        self.record(role, [seconds * CHECK_TO_REAL])

    def _save(self) -> None:
        self.file.parent.mkdir(parents=True, exist_ok=True)
        part = self.file.with_suffix(".part")
        part.write_text(json.dumps({"choice": self.choice, "speeds": self.speeds}))
        part.replace(self.file)
