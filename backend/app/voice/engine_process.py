"""Run the voice engine's server on a private Unix socket instead of a network port.

The engine's own server has no authentication, so nothing but our backend should reach it.
Usage: python -m app.voice.engine_process SOCKET_PATH [engine options]
"""

from __future__ import annotations

import gc
import os
import shutil
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

from fastapi import Body


SPEED_CHECK = "Akhora speed check: "


def stop_with_parent() -> None:
    """The backend holds our stdin open. If it dies, stdin closes and we must not linger."""
    sys.stdin.buffer.read()
    os._exit(0)


def shorten_espeak_path(folder: Path) -> None:
    """espeak-ng silently ignores a data path of 160 or more bytes, then fails to start.

    phonemizer resolves symlinks, so a long install path needs a real copy somewhere shorter.
    """
    import espeakng_loader

    data = espeakng_loader.get_data_path()
    if len(os.fsencode(data)) < 150:
        return
    copy = folder / "espeak-ng-data"
    shutil.copytree(data, copy, dirs_exist_ok=True)
    espeakng_loader.get_data_path = lambda: str(copy)


def move_torch_cache(folder: Path) -> None:
    """The engine library puts torch's cache inside its own package, but macOS runs a freshly downloaded app read-only.

    It sets the path while it is imported, so replacing the function is the only way to have the last word.
    """
    from torch._inductor.runtime import cache_dir_utils

    cache = folder / "torch-cache"

    def cache_dir() -> str:
        cache.mkdir(parents=True, exist_ok=True)
        return str(cache)

    cache_dir_utils.cache_dir = cache_dir


def add_judge(app) -> None:
    """Let the backend put short questions to the language model the engine has already loaded.

    Uses the engine's own locks, so a question waits its turn behind live replies.
    """
    from mlx_lm import generate
    from speech_to_speech.LLM.language_model import LanguageModelHandler
    from speech_to_speech.utils.mlx_lock import MLXLockContext

    handler = next(part for part in gc.get_objects() if isinstance(part, LanguageModelHandler))

    def ask(question: dict = Body()) -> dict:
        messages = [{"role": "system", "content": question["system"]}, {"role": "user", "content": question["user"]}]
        prompt = handler.tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True, enable_thinking=False
        )
        with handler._generation_lock, MLXLockContext(handler_name="Judge"):
            return {"text": generate(handler.model, handler.tokenizer, prompt=prompt, max_tokens=question["max_tokens"])}

    app.add_api_route("/ask", ask, methods=["POST"])


def check_speed() -> None:
    """Print how long the language model takes to its first full sentence, on a typical question."""
    from mlx_lm import stream_generate
    from speech_to_speech.LLM.language_model import LanguageModelHandler
    from speech_to_speech.utils.mlx_lock import MLXLockContext

    from app.scenes import SCENES

    handler = next(part for part in gc.get_objects() if isinstance(part, LanguageModelHandler))
    messages = [
        {"role": "system", "content": SCENES["job-interview"].instructions()},
        {"role": "user", "content": "Hi, I'm applying for the product manager role. I've led a small team for years."},
    ]
    prompt = handler.tokenizer.apply_chat_template(messages, add_generation_prompt=True, enable_thinking=False)
    taken = []
    with handler._generation_lock, MLXLockContext(handler_name="SpeedCheck"):
        for _ in range(3):
            started, text = time.perf_counter(), ""
            for part in stream_generate(handler.model, handler.tokenizer, prompt, max_tokens=40):
                text += part.text
                if text.rstrip().endswith((".", "?", "!")):
                    break
            taken.append(time.perf_counter() - started)
    print(f"{SPEED_CHECK}{min(taken):.2f}", flush=True)


def add_pace(app) -> None:
    """Let the backend change how fast the voice speaks. Takes effect from the next sentence."""
    from speech_to_speech.TTS.kokoro_handler import KokoroTTSHandler

    handler = next(part for part in gc.get_objects() if isinstance(part, KokoroTTSHandler))

    def set_pace(pace: float = Body(embed=True)) -> None:
        handler.speed = pace

    app.add_api_route("/pace", set_pace, methods=["POST"], status_code=204)


def main() -> None:
    socket_path, *options = sys.argv[1:]
    threading.Thread(target=stop_with_parent, daemon=True).start()

    shorten_espeak_path(Path(socket_path).resolve().parent)
    move_torch_cache(Path(socket_path).resolve().parent)

    import uvicorn
    from speech_to_speech.api.openai_realtime import server
    from speech_to_speech.s2s_pipeline import run_pipeline_command

    def config(app, host, port, **settings):
        add_judge(app)
        add_pace(app)
        if os.environ.get("AKHORA_SPEED_CHECK"):
            check_speed()
        return uvicorn.Config(app, uds=socket_path, **settings)

    server.uvicorn = SimpleNamespace(Config=config, Server=uvicorn.Server)
    run_pipeline_command("serve", options)


if __name__ == "__main__":
    main()
