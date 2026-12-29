"""The app's local server: the interface, setup status and live sessions."""

from __future__ import annotations

import logging
import os
import secrets
import signal
import sys
import threading
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
import uvicorn
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.datastructures import Headers

from app import models as model_files
from app.feedback.coach import write_report
from app.feedback.conversation import Conversation
from app.feedback.lesson import COACH_VOICE
from app.models import VOICE_ROLES, Downloader, load_models
from app.scene_writer import draft_scene
from app.scenes import SCENES, VOICES, Scene, SceneDraft
from app.store import Store, new_id
from app.voice.engine import VoiceEngine, voice_file
from app.voice.relay import LessonSession, LiveSession, VoiceModel

logger = logging.getLogger(__name__)
TOKEN_HEADER = "x-akhora-token"
MIN_MEMORY_GB = 16


class RequireToken:
    """Refuse every request, page or socket, that lacks this launch's token."""

    def __init__(self, app, token: str) -> None:
        self.app = app
        self.token = token.encode()

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] == "lifespan":
            return await self.app(scope, receive, send)
        given = Headers(scope=scope).get(TOKEN_HEADER, "")
        if secrets.compare_digest(given.encode(), self.token):
            return await self.app(scope, receive, send)
        if scope["type"] == "websocket":
            return await send({"type": "websocket.close", "code": 4401})
        await send({"type": "http.response.start", "status": 401, "headers": []})
        await send({"type": "http.response.body", "body": b""})


class SceneRequest(BaseModel):
    request: str = Field(min_length=3, max_length=2000)


def create_app(token: str, frontend: Path | None = None) -> FastAPI:
    models = load_models()
    downloader = Downloader([models[role] for role in VOICE_ROLES])
    engine = VoiceEngine()
    store = Store(model_files.DATA / "akhora.db")

    def find_scene(scene_id: str) -> Scene | None:
        if scene_id in SCENES:
            return SCENES[scene_id]
        return next((Scene(**scene) for scene in store.scenes() if scene["id"] == scene_id), None)

    def need_voice() -> None:
        if engine.state != "ready":
            raise HTTPException(503, "The voice engine isn’t ready.")

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        yield
        engine.stop()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(RequireToken, token=token)

    @app.get("/api/system")
    def system() -> dict:
        memory_gb = round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30)
        paths = downloader.paths()
        if paths and engine.state == "stopped":
            engine.start(paths)
        return {
            "memory_gb": memory_gb,
            "enough_memory": memory_gb >= MIN_MEMORY_GB,
            "models": {
                "ready": paths is not None,
                "downloading": downloader.running,
                "error": downloader.error,
                **downloader.progress(),
            },
            "voice": engine.state,
            "voice_step": engine.step,
        }

    @app.post("/api/system/download", status_code=202)
    def start_download() -> None:
        downloader.start()

    @app.post("/api/system/voice/restart", status_code=202)
    def restart_voice() -> None:
        if engine.state == "failed" and (paths := downloader.paths()):
            engine.start(paths)

    @app.get("/api/voices")
    def voices() -> list[dict]:
        return [{"id": voice, "label": label} for voice, label in VOICES.items()]

    @app.get("/api/scenes")
    def scenes() -> list[dict]:
        return [scene.public() for scene in (*SCENES.values(), *(Scene(**made) for made in store.scenes()))]

    @app.post("/api/scenes", status_code=201)
    def create_scene(draft: SceneDraft) -> dict:
        scene = Scene(id=new_id(), custom=True, **draft.model_dump())
        store.save_scene(scene.model_dump())
        return scene.public()

    @app.post("/api/scenes/draft")
    async def write_scene(wanted: SceneRequest) -> SceneDraft:
        need_voice()
        try:
            async with VoiceModel(engine.socket) as model:
                draft = await draft_scene(model.ask, wanted.request)
        except httpx.HTTPError as error:
            raise HTTPException(502, "The model didn’t answer.") from error
        if draft is None:
            raise HTTPException(502, "The model couldn’t write this scene.")
        return draft

    @app.put("/api/scenes/{scene_id}")
    def change_scene(scene_id: str, draft: SceneDraft) -> dict:
        known = find_scene(scene_id)
        if known is None or not known.custom:
            raise HTTPException(404)
        scene = Scene(id=scene_id, custom=True, **draft.model_dump())
        store.save_scene(scene.model_dump())
        return scene.public()

    @app.delete("/api/scenes/{scene_id}", status_code=204)
    def delete_scene(scene_id: str) -> Response:
        if not store.delete_scene(scene_id):
            raise HTTPException(404)
        return Response(status_code=204)

    @app.get("/api/sessions")
    def sessions() -> list[dict]:
        return store.sessions()

    @app.get("/api/sessions/{session_id}")
    def session(session_id: str) -> dict:
        found = store.session(session_id)
        if found is None:
            raise HTTPException(404)
        found["scene"] = Scene(**found["scene"]).public()
        del found["speech"]
        return found

    @app.delete("/api/sessions/{session_id}", status_code=204)
    def delete_session(session_id: str) -> Response:
        if not store.delete_session(session_id):
            raise HTTPException(404)
        return Response(status_code=204)

    @app.post("/api/sessions/{session_id}/report", status_code=204)
    async def make_report(session_id: str) -> Response:
        """For a conversation that ended before its report was written."""
        found = store.session(session_id)
        if found is None:
            raise HTTPException(404)
        need_voice()

        async def progress(percent: int, step: str) -> None:
            pass

        talk = Conversation.restore(found["turns"], found["speech"])
        try:
            async with VoiceModel(engine.socket) as model:
                report = await write_report(model.ask, Scene(**found["scene"]), talk, progress)
        except (httpx.HTTPError, RuntimeError) as error:
            raise HTTPException(502, "The report couldn’t be made.") from error
        store.save_report(session_id, report)
        return Response(status_code=204)

    async def hold(window: WebSocket, start) -> None:
        """Run a voice session until it ends or the window goes away."""
        paths = downloader.paths()
        if start is None or paths is None or engine.state != "ready":
            await window.close(code=4404)
            return
        await window.accept()
        try:
            await start(paths["tts"]).run()
            await window.close()
        except (WebSocketDisconnect, RuntimeError):
            pass  # the window was closed first

    @app.websocket("/api/scenes/{scene_id}/live")
    async def live(window: WebSocket, scene_id: str) -> None:
        scene = find_scene(scene_id)
        await hold(
            window,
            scene and (lambda tts: LiveSession(window, engine.socket, scene, voice_file(tts, scene.voice), store)),
        )

    @app.websocket("/api/sessions/{session_id}/learn")
    async def learn(window: WebSocket, session_id: str) -> None:
        found = store.session(session_id)
        teachable = found and found["report"] and not found["report"]["too_short"]
        await hold(
            window,
            (lambda tts: LessonSession(window, engine.socket, found, voice_file(tts, COACH_VOICE), store))
            if teachable
            else None,
        )

    @app.get("/api/{path:path}")
    def unknown(path: str) -> None:
        raise HTTPException(404)

    if frontend:
        app.mount("/", StaticFiles(directory=frontend, html=True))
    return app


def stop_with_parent() -> None:
    """The desktop app holds our stdin open. If it crashes, shut down cleanly."""
    sys.stdin.buffer.read()
    os.kill(os.getpid(), signal.SIGTERM)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    frontend = os.environ.get("AKHORA_FRONTEND")
    app = create_app(os.environ["AKHORA_TOKEN"], Path(frontend) if frontend else None)
    if os.environ.get("AKHORA_PARENT_STDIN"):
        threading.Thread(target=stop_with_parent, daemon=True).start()
    uvicorn.run(
        app, host="127.0.0.1", port=int(os.environ["AKHORA_PORT"]), log_level="warning", timeout_graceful_shutdown=2
    )


if __name__ == "__main__":
    main()
