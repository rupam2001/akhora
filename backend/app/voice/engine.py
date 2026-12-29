"""Start, watch and stop the voice engine process."""

from __future__ import annotations

import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from collections import deque
from pathlib import Path
from typing import Literal

from app.voice.engine_process import SPEED_CHECK

logger = logging.getLogger(__name__)

# Small fixed files (turn detection, language data) that ship inside the app.
ASSETS = Path(os.environ.get("AKHORA_ASSETS", Path(__file__).resolve().parents[2] / ".assets"))
DELAY = re.compile(r" llm_first_tts=(\d+(?:\.\d+)?)s .*\bstatus=completed\b.*\bsource=speech\b")
State = Literal["stopped", "starting", "ready", "failed"]

# What the engine logs as it begins loading each part, in order.
STEPS = (
    ("hearing", "Loading Parakeet"),
    ("thinking", "LLM Language Model Handler setup"),
    ("speaking", "Loading Kokoro model"),
)


def voice_file(tts: Path, voice: str) -> str:
    return str(tts / "voices" / f"{voice}.safetensors")


def engine_options(paths: dict[str, Path]) -> list[str]:
    return [
        "--stt", "parakeet-tdt", "--parakeet_tdt_model_name", str(paths["stt"]),
        "--llm_backend", "mlx-lm", "--model_name", str(paths["fast"]),
        "--tts", "kokoro", "--kokoro_model_name", str(paths["tts"]),
        "--kokoro_voice", voice_file(paths["tts"], "af_heart"), "--kokoro_lang_code", "a",
        "--smart_turn_model_path", str(ASSETS / "smart-turn-v3.2-cpu.onnx"),
        "--stream_batch_sentences", "1",
        "--barge_in_ms", "200",
    ]  # fmt: skip


class VoiceEngine:
    def __init__(self) -> None:
        self.state: State = "stopped"
        self.step: str | None = None
        self.socket = ""
        self.delays: list[float] = []  # seconds to the language model's first sentence, for each reply
        self.speed_check: float | None = None  # the same, measured while starting
        self._process: subprocess.Popen[str] | None = None

    def start(self, paths: dict[str, Path], check_speed: bool = False) -> None:
        if self.state in ("starting", "ready"):
            return
        self._clear_socket()
        self.state = "starting"
        self.step = None
        self.delays = []
        self.speed_check = None
        self.socket = str(Path(tempfile.mkdtemp(prefix="akhora-")) / "voice.sock")
        env = {
            **os.environ,
            "AKHORA_SPEED_CHECK": "1" if check_speed else "",
            "PYTHONUNBUFFERED": "1",
            # Everything is on disk by now, so the engine never needs the network.
            "HF_HUB_OFFLINE": "1",
            "TORCH_HOME": str(ASSETS / "torch"),
            "NLTK_DATA": str(ASSETS / "nltk_data"),
        }
        self._process = subprocess.Popen(
            [sys.executable, "-m", "app.voice.engine_process", self.socket, *engine_options(paths)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
            env=env,
        )
        threading.Thread(target=self._watch, args=(self._process,), daemon=True).start()

    def _watch(self, process: subprocess.Popen[str]) -> None:
        startup: deque[str] = deque(maxlen=40)
        assert process.stdout is not None
        for line in process.stdout:
            if process is not self._process:
                return  # replaced by a newer engine
            if self.state == "starting":
                if line.startswith(SPEED_CHECK):
                    self.speed_check = float(line.removeprefix(SPEED_CHECK))
                startup.append(line.rstrip())
                self.step = next((step for step, text in STEPS if text in line), self.step)
                if "Application startup complete" in line:
                    self.state = "ready"
                    logger.info("Voice engine ready")
            elif " latency: " in line:
                logger.info(line[line.index("Turn ") :].rstrip())
                if delay := DELAY.search(line):
                    self.delays.append(float(delay[1]))
            # Other lines may quote what was said, so they are dropped.
        code = process.wait()
        if self.state == "stopped" or process is not self._process:
            return
        if self.state == "starting":
            logger.error("Voice engine failed to start (%s):\n%s", code, "\n".join(startup))
        else:
            logger.error("Voice engine stopped unexpectedly (%s)", code)
        self.state = "failed"

    def stop(self) -> None:
        self.state = "stopped"
        if self._process is None:
            return
        self._process.terminate()
        try:
            self._process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self._process.kill()
            self._process.wait()
        self._clear_socket()

    def _clear_socket(self) -> None:
        if self.socket:
            shutil.rmtree(Path(self.socket).parent, ignore_errors=True)
            self.socket = ""
