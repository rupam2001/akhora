"""Relay a live session between the app window and the private voice engine."""

from __future__ import annotations

import asyncio
import json
import logging
import math
from collections.abc import Coroutine

import httpx
import websockets
from fastapi import WebSocket, WebSocketDisconnect

from app.feedback.coach import rate_answer, write_report
from app.feedback.conversation import Conversation
from app.feedback.lesson import Lesson
from app.scenes import Scene
from app.store import Store, new_id, now

logger = logging.getLogger(__name__)
SCORE_EVERY_S = 0.5
SLOWEST, FASTEST = 0.7, 1.3

# The window may only send these. Session setup stays on our side.
ALLOWED = {
    "input_audio_buffer.append",
    "conversation.item.truncate",
    "conversation.item.retrieve",
    "response.cancel",
}


def opening(instructions: str, voice_path: str, cue: str) -> list[dict]:
    """Set the speaker's character and have them speak first."""
    return [
        {
            "type": "session.update",
            "session": {
                "type": "realtime",
                "instructions": instructions,
                "audio": {"output": {"voice": voice_path}},
                "extensions": ["speech_to_speech.input_audio_transcription.snapshot"],
            },
        },
        {
            "type": "conversation.item.create",
            "item": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": cue}]},
        },
        {"type": "response.create"},
    ]


def set_instructions(text: str) -> dict:
    return {"type": "session.update", "session": {"type": "realtime", "instructions": text}}


async def connect(socket_path: str) -> tuple[websockets.ClientConnection, dict]:
    """Join the engine. It takes one session at a time and needs a moment to clear the last one."""
    for attempt in range(20):
        engine = await websockets.unix_connect(socket_path, "ws://voice/v1/realtime", max_size=None)
        first = json.loads(await engine.recv())
        if first["type"] == "session.created" or attempt == 19:
            break
        await engine.close()
        await asyncio.sleep(0.25)
    return engine, first


def read_pace(value: object) -> float:
    """A speaking speed from the window, kept where the voice still sounds natural. 1 is normal."""
    try:
        pace = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return 1.0
    return min(FASTEST, max(SLOWEST, pace)) if math.isfinite(pace) else 1.0


async def set_pace(socket_path: str, pace: float) -> None:
    transport = httpx.AsyncHTTPTransport(uds=socket_path)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://voice", timeout=5) as engine:
            (await engine.post("/pace", json={"pace": pace})).raise_for_status()
    except httpx.HTTPError as error:  # not worth ending a conversation over
        logger.warning("Pace not changed: %s", type(error).__name__)


class VoiceModel:
    """Short questions to the language model the voice engine has loaded."""

    def __init__(self, socket_path: str) -> None:
        self._client = httpx.AsyncClient(
            transport=httpx.AsyncHTTPTransport(uds=socket_path), base_url="http://voice", timeout=60
        )

    async def __aenter__(self) -> VoiceModel:
        return self

    async def __aexit__(self, *_) -> None:
        await self._client.aclose()

    async def ask(self, system: str, question: str, max_tokens: int) -> str:
        response = await self._client.post("/ask", json={"system": system, "user": question, "max_tokens": max_tokens})
        response.raise_for_status()
        return response.json()["text"]


class VoiceSession:
    """A spoken conversation: passes events both ways and saves it as it goes."""

    cue = "(Begin.)"

    def __init__(self, window: WebSocket, socket_path: str, instructions: str, voice_path: str, store: Store) -> None:
        self.window = window
        self.socket_path = socket_path
        self.instructions = instructions
        self.voice_path = voice_path
        self.store = store
        self.id = new_id()
        self.started_at = now()
        self.conversation = Conversation()

    async def tell(self, kind: str, **fields) -> None:
        await self.window.send_text(json.dumps({"type": f"akhora.{kind}", **fields}))

    def background(self) -> list[Coroutine]:
        """Work to run beside the conversation."""
        return []

    async def reply_finished(self, engine: websockets.ClientConnection) -> None:
        """The partner's reply is ready and playing, so the model is free for a moment."""

    def _save(self) -> None:
        raise NotImplementedError

    async def save(self) -> bool:
        """Nothing is kept until the user has said something."""
        if not self.conversation.user_texts():
            return False
        await asyncio.to_thread(self._save)
        return True

    async def talk(self) -> bool:
        """Returns True if the user ended the conversation, False if the window or the engine went away."""
        engine, first = await connect(self.socket_path)
        async with engine:
            await self.window.send_text(json.dumps(first))
            if first["type"] != "session.created":
                return False
            await set_pace(self.socket_path, read_pace(self.window.query_params.get("pace")))
            for event in opening(self.instructions, self.voice_path, self.cue):
                await engine.send(json.dumps(event))
            window = asyncio.create_task(self._from_window(engine))
            tasks = [window, asyncio.create_task(self._from_engine(engine)), *map(asyncio.create_task, self.background())]
            try:
                await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
                return window.done() and window.result()
            finally:
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
                self.conversation.finish()
                await self.save()

    async def _from_window(self, engine: websockets.ClientConnection) -> bool:
        try:
            while True:
                text = await self.window.receive_text()
                event = json.loads(text)
                kind = event.get("type")
                if kind == "akhora.end":
                    return True
                if kind == "akhora.playback":
                    self.conversation.meter.set_partner_speaking(bool(event.get("speaking")))
                elif kind == "akhora.pace":
                    await set_pace(self.socket_path, read_pace(event.get("pace")))
                elif kind in ALLOWED:
                    if kind == "input_audio_buffer.append":
                        self.conversation.hear(event["audio"])
                    await engine.send(text)
        except WebSocketDisconnect:
            return False

    async def _from_engine(self, engine: websockets.ClientConnection) -> None:
        async for message in engine:
            text = message if isinstance(message, str) else message.decode()
            event = json.loads(text)
            self.conversation.follow(event)
            await self.window.send_text(text)
            if event["type"] == "response.done":
                await self.save()
                await self.reply_finished(engine)


class LiveSession(VoiceSession):
    """Conversation mode: keeps score, and writes the report at the end."""

    cue = "(The rehearsal starts now. Greet me and open the conversation.)"

    def __init__(self, window: WebSocket, socket_path: str, scene: Scene, voice_path: str, store: Store) -> None:
        super().__init__(window, socket_path, scene.instructions(), voice_path, store)
        self.scene = scene
        self.model = VoiceModel(socket_path)
        self._rating: asyncio.Task | None = None

    def _save(self) -> None:
        talk = self.conversation
        self.store.save_session(
            self.id, self.scene.model_dump(), self.started_at, talk.meter.now, talk.saved_turns(), talk.saved_speech()
        )

    def background(self) -> list[Coroutine]:
        return [self._keep_score()]

    async def reply_finished(self, engine: websockets.ClientConnection) -> None:
        if self._rating is None or self._rating.done():
            self._rating = asyncio.create_task(self._rate())

    async def run(self) -> None:
        async with self.model:
            try:
                finished = await self.talk()
            finally:
                if self._rating:
                    self._rating.cancel()
            if finished:
                await self._report()

    async def _rate(self) -> None:
        waiting = self.conversation.unrated_answer()
        if waiting is None:
            return
        item, asked, answered = waiting
        try:
            rating = await rate_answer(self.model.ask, asked, answered)
        except httpx.HTTPError as error:
            logger.warning("Live rating failed: %s", type(error).__name__)
            return
        if rating:
            self.conversation.ratings[item] = (rating.answer, rating.grammar)

    async def _keep_score(self) -> None:
        last = None
        while True:
            await asyncio.sleep(SCORE_EVERY_S)
            score = self.conversation.live_score()
            if score != last and score["overall"] is not None:
                await self.tell("score", **score)
                last = score

    async def _report(self) -> None:
        """Written even if the window has gone, because the report is saved."""

        async def progress(percent: int, step: str) -> None:
            try:
                await self.tell("report_progress", percent=percent, step=step)
            except (WebSocketDisconnect, RuntimeError):
                pass

        saved = bool(self.conversation.user_texts())
        try:
            report = await write_report(self.model.ask, self.scene, self.conversation, progress)
        except (httpx.HTTPError, RuntimeError) as error:
            logger.warning("Report failed: %s", type(error).__name__)
        else:
            if saved:
                await asyncio.to_thread(self.store.save_report, self.id, report)
        await self.tell("report_done", session_id=self.id if saved else None)


class LessonSession(VoiceSession):
    """Learn mode: a coach talks the user through a saved conversation, one point at a time."""

    cue = "(The lesson starts now. Greet me, say one thing I did well in the practice, then start teaching.)"

    def __init__(self, window: WebSocket, socket_path: str, session: dict, voice_path: str, store: Store) -> None:
        talk = Conversation.restore(session["turns"], session["speech"])
        scene = session["scene"]
        self.lesson = Lesson(scene, talk.transcript(scene["partner"]), session["report"])
        super().__init__(window, socket_path, self.lesson.instructions(), voice_path, store)
        self.session_id = session["id"]
        self._heard: set[str] = set()

    def _save(self) -> None:
        self.store.save_lesson(
            self.id, self.session_id, self.started_at, self.conversation.meter.now, self.conversation.saved_turns()
        )

    async def run(self) -> None:
        points = [point.model_dump(include={"title", "detail"}) for point in self.lesson.points]
        await self.tell("lesson_plan", points=points)
        if await self.talk():
            await self.tell("lesson_done")

    async def reply_finished(self, engine: websockets.ClientConnection) -> None:
        """The coach has answered the learner, so any move to the next point counts from here."""
        moved = False
        for item, (speaker, text) in self.conversation.turns.items():
            if speaker == "user" and item not in self._heard:
                self._heard.add(item)
                moved = self.lesson.heard(text) or moved
        if moved:
            await engine.send(json.dumps(set_instructions(self.lesson.instructions())))
            await self.tell("lesson_point", index=self.lesson.at)
