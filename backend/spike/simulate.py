"""Hold a simulated spoken conversation with a running server (`spike.talk --serve`).

A Mac system voice plays the candidate, paced like a live microphone. Measures, as a client hears it:
  reply_start  end of speech -> first reply audio (no speaker delay)
  cut_in       start of speech over a reply -> server says to stop playback
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import statistics
import subprocess
import tempfile
import time
from pathlib import Path

import numpy as np
import soundfile as sf
import websockets

RATE = 16000
CHUNK = RATE // 50  # 20 ms
ANSWERS = [
    "Hi Sam, thanks for having me. I have been a product manager for about five years.",
    "Last year I led a checkout redesign, and we raised completed payments by eight percent.",
    "The hardest part was getting the design and engineering teams to agree on scope.",
    "I ran a short experiment with ten percent of customers before the full launch.",
    "If I did it again, I would talk to the support team much earlier.",
    "I want this role because I enjoy solving problems for small businesses.",
]
CUT_IN = "Sorry, can I stop you there for a moment?"


def speech(text: str, folder: Path) -> np.ndarray:
    path = folder / "say.wav"
    subprocess.run(["say", text, "-o", path, "--file-format=WAVE", f"--data-format=LEI16@{RATE}"], check=True)
    audio, _ = sf.read(path, dtype="int16")
    loud = np.flatnonzero(np.abs(audio) > 300)
    return audio[loud[0] : loud[-1] + 1]  # trimmed, so its edges are the true start and end of speech


class Caller:
    def __init__(self, ws) -> None:
        self.ws = ws
        self.queue = np.zeros(0, dtype=np.int16)
        self.said = asyncio.Event()
        self.events: asyncio.Queue[tuple[float, dict]] = asyncio.Queue()

    async def microphone(self) -> None:
        due = time.perf_counter()
        while True:
            chunk, self.queue = self.queue[:CHUNK], self.queue[CHUNK:]
            speaking = len(chunk) > 0
            chunk = np.pad(chunk, (0, CHUNK - len(chunk)))
            due += CHUNK / RATE
            await asyncio.sleep(max(0, due - time.perf_counter()))
            audio = base64.b64encode(chunk.tobytes()).decode()
            await self.ws.send(json.dumps({"type": "input_audio_buffer.append", "audio": audio}))
            if speaking and len(self.queue) == 0:
                self.said.set()

    async def listen(self) -> None:
        async for raw in self.ws:
            await self.events.put((time.perf_counter(), json.loads(raw)))

    async def say(self, audio: np.ndarray) -> float:
        self.said.clear()
        self.queue = audio
        await self.said.wait()
        return time.perf_counter()

    async def wait_for(self, *types: str, timeout: float = 30) -> tuple[float, dict]:
        async with asyncio.timeout(timeout):
            while True:
                at, event = await self.events.get()
                if event["type"] == "error":
                    raise RuntimeError(event)
                if event["type"] in types:
                    return at, event


AUDIO = ("response.output_audio.delta", "response.audio.delta")


async def run(url: str, turns: int, cut_ins: int, show_text: bool, token: str | None) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        answers = [speech(text, Path(tmp)) for text in ANSWERS]
        interruption = speech(CUT_IN, Path(tmp))
    replies: list[float] = []
    stops: list[float] = []
    async with websockets.connect(url, max_size=None, additional_headers={"x-akhora-token": token} if token else None) as ws:
        caller = Caller(ws)
        tasks = [asyncio.create_task(caller.microphone()), asyncio.create_task(caller.listen())]
        try:
            await caller.wait_for("session.created")
            if token:  # through the app's server, the partner speaks first
                _, event = await caller.wait_for("response.output_audio_transcript.done")
                print("  opening:", event["transcript"])
                await caller.wait_for("response.done")
                await asyncio.sleep(len(event["transcript"]) / 15)
            for turn in range(turns):
                ended = await caller.say(answers[turn % len(answers)])
                first, event = await caller.wait_for(*AUDIO)
                replies.append(first - ended)
                if turn >= turns - cut_ins:
                    await asyncio.sleep(0.8)
                    while not caller.events.empty():
                        caller.events.get_nowait()
                    started = time.perf_counter()
                    caller.queue = interruption
                    at, _ = await caller.wait_for("input_audio_buffer.speech_started")
                    stops.append(at - started)
                    await caller.wait_for(*AUDIO)
                    await caller.wait_for("response.done")
                    await asyncio.sleep(4)
                    continue
                seconds = 0.0
                while event["type"] != "response.done":
                    if event["type"] in AUDIO:
                        seconds += len(base64.b64decode(event["delta"])) / 2 / RATE
                    if show_text and event["type"].endswith("audio_transcript.done"):
                        print("  reply:", event["transcript"])
                    _, event = await caller.wait_for(
                        *AUDIO, "response.done", "response.output_audio_transcript.done"
                    )
                # Let the reply finish playing, then pause like a person would.
                await asyncio.sleep(max(0, first + seconds - time.perf_counter()) + 0.5)
        finally:
            for task in tasks:
                task.cancel()
            for name, values in (("reply_start", replies), ("cut_in", stops)):
                if values:
                    print(f"{name}: median {statistics.median(values):.2f}s  all {[round(v, 2) for v in values]}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--url", default="ws://127.0.0.1:8765/v1/realtime")
    parser.add_argument("--turns", type=int, default=6)
    parser.add_argument("--cut-ins", type=int, default=2, help="how many of the last turns to interrupt")
    parser.add_argument("--show-text", action="store_true")
    parser.add_argument("--token", help="connect through the app's server (app.main) with its token")
    options = parser.parse_args()
    asyncio.run(run(options.url, options.turns, options.cut_ins, options.show_text, options.token))
