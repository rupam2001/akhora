"""M0: talk to the assistant in the terminal, using only local models.

    uv run python -m spike.talk                 # laptop speakers, echo cancellation on
    uv run python -m spike.talk --headphones
    uv run python -m spike.talk --serve         # server only, no microphone
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

from app.models import VOICE_ROLES, installed, load_models
from spike.latency import format_summary, parse_line, summarise

RUNS = Path(__file__).parent / "runs"
PROMPT = (
    "You are Sam, a friendly but probing interviewer running a practice job interview. "
    "This is a spoken conversation: reply in one to three short sentences, with no lists or formatting. "
    "Ask one question at a time and follow up on what the candidate actually said."
)


def build_command(args: argparse.Namespace, paths: dict[str, str]) -> list[str]:
    command = [
        str(Path(sys.executable).with_name("speech-to-speech")),
        "serve" if args.serve else "local",
        "--stt", "parakeet-tdt", "--parakeet_tdt_model_name", paths["stt"],
        "--llm_backend", "mlx-lm", "--model_name", paths["fast"],
        "--tts", "kokoro", "--kokoro_model_name", paths["tts"],
        "--kokoro_voice", args.voice, "--kokoro_lang_code", args.voice[0],
        "--init_chat_prompt", PROMPT,
        "--stream_batch_sentences", str(args.sentences),
        "--speculative_reopen_ms", str(args.grace_ms),
        "--barge_in_ms", str(args.barge_in_ms),
    ]  # fmt: skip
    if not args.serve:
        command.append("--verbose")
        if not args.headphones:
            command.append("--echo-cancellation")
    return command


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--headphones", action="store_true", help="turn echo cancellation off")
    parser.add_argument("--serve", action="store_true", help="run the server without a microphone")
    parser.add_argument("--voice", default="af_heart", help="Kokoro voice, such as af_heart or am_michael")
    parser.add_argument("--sentences", type=int, default=1, help="sentences to wait for before speaking")
    parser.add_argument("--grace-ms", type=int, default=800, help="how long a finished turn can be reopened")
    parser.add_argument("--barge-in-ms", type=int, default=200, help="speech needed to interrupt")
    return parser.parse_args(argv)


def main() -> None:
    args = parse_args()
    models = load_models()
    paths = {role: str(installed(models[role]) or sys.exit(f"Run: python -m app.models {role}")) for role in VOICE_ROLES}
    RUNS.mkdir(exist_ok=True)
    run_file = RUNS / f"{time.strftime('%Y%m%d-%H%M%S')}.jsonl"
    records: list[dict] = []

    process = subprocess.Popen(
        build_command(args, paths),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        env={**os.environ, "PYTHONUNBUFFERED": "1"},
    )
    # Ctrl+C reaches the engine too; let it shut down, then print the summary.
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    signal.signal(signal.SIGTERM, lambda *_: process.terminate())
    assert process.stdout is not None
    with run_file.open("w") as out:
        for line in process.stdout:
            print(line, end="", flush=True)
            if record := parse_line(line):
                record["settings"] = {k: getattr(args, k) for k in ("sentences", "grace_ms", "barge_in_ms")}
                records.append(record)
                out.write(json.dumps(record) + "\n")
                out.flush()
    process.wait()
    if records:
        print(f"\n{format_summary(summarise(records))}\nSaved timings to {run_file}")


if __name__ == "__main__":
    main()
