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
from app.model_choice import AUTO, MIN_TURNS, ModelChoice, memory_gb
from app.models import Downloader, load_models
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


class ModelRequest(BaseModel):
    role: str


def create_app(token: str, frontend: Path | None = None) -> FastAPI:
    models = load_models()
    speech = [models["stt"], models["tts"]]
    choice = ModelChoice(models, model_files.DATA / "model.json", memory_gb())
    downloader = Downloader([*speech, choice.wanted()])
    engine = VoiceEngine()
    engine_lock = threading.Lock()
    using = {"role": None, "talks": 0}  # the language model the engine has, and open conversations
    store = Store(model_files.DATA / "akhora.db")

    def find_scene(scene_id: str) -> Scene | None:
        if scene_id in SCENES:
            return SCENES[scene_id]
        return next((Scene(**scene) for scene in store.scenes() if scene["id"] == scene_id), None)

    def on_disk() -> list:
        return [model for model in choice.options if downloader.find(model)]

    def ready() -> bool:
        return all(map(downloader.find, speech)) and bool(on_disk())

    def start_engine() -> None:
        model = choice.usable(on_disk())
        paths = {role.role: downloader.find(role) for role in speech}
        using["role"] = model.role
        engine.start({**paths, "fast": downloader.find(model)}, check_speed=choice.seconds(model) is None)

    def switch() -> None:
        """Load the model that should be in use, if it isn't already. Never during a conversation."""
        if not using["talks"] and choice.usable(on_disk()).role != using["role"]:
            engine.stop()
            start_engine()

    def keep_engine() -> None:
        """Start the engine once its models are here, and step down if its first speed check was too slow."""
        with engine_lock:
            if engine.state == "stopped" and ready():
                start_engine()
            elif engine.state == "ready" and engine.speed_check is not None:
                choice.record_check(using["role"], engine.speed_check)
                engine.speed_check = None
                switch()

    def language() -> dict:
        return {
            "choice": choice.choice,
            "active": using["role"],
            "recommended": choice.recommended().role,
            "options": [
                {
                    "role": model.role,
                    "label": model.label,
                    "size_gb": model.size_gb,
                    "min_memory_gb": model.min_memory_gb,
                    "fits": choice.fits(model),
                    "slow": choice.slow(model),
                    "installed": downloader.find(model) is not None,
                    "seconds": choice.seconds(model),
                }
                for model in choice.options
            ],
        }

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
        keep_engine()
        if not downloader.running and not ready():
            downloader.models = [*speech, choice.wanted()]
        return {
            "memory_gb": choice.memory,
            "enough_memory": choice.memory >= MIN_MEMORY_GB,
            "language": language(),
            "models": {
                "ready": ready(),
                "downloading": downloader.running,
                "error": downloader.error,
                **downloader.progress(),
            },
            "voice": engine.state,
            "voice_step": engine.step,
        }

    @app.post("/api/system/download", status_code=202)
    def start_download() -> None:
        downloader.start([*speech, choice.wanted()])

    @app.post("/api/system/models/{role}/download", status_code=202)
    def download_model(role: str) -> None:
        if role not in choice.roles:
            raise HTTPException(404)
        if downloader.running:
            raise HTTPException(409, "Another download is running.")
        downloader.start([models[role]])

    @app.put("/api/system/model", status_code=204)
    def choose_model(wanted: ModelRequest) -> Response:
        if wanted.role not in (AUTO, *choice.roles):
            raise HTTPException(404)
        if using["talks"]:
            raise HTTPException(409, "End the conversation first.")
        with engine_lock:
            choice.choose(wanted.role)
            if engine.state in ("ready", "failed"):
                switch()
        return Response(status_code=204)

    @app.post("/api/system/voice/restart", status_code=202)
    def restart_voice() -> None:
        with engine_lock:
            if engine.state == "failed" and ready():
                start_engine()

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
        if start is None or engine.state != "ready":
            await window.close(code=4404)
            return
        using["talks"] += 1
        engine.delays.clear()
        try:
            await window.accept()
            await start(downloader.find(models["tts"])).run()
            await window.close()
        except (WebSocketDisconnect, RuntimeError):
            pass  # the window was closed first
        finally:
            using["talks"] -= 1
            # Real replies are the best measure. A slow model is replaced the next time Akhora opens.
            if len(engine.delays) >= MIN_TURNS:
                choice.record(using["role"], engine.delays)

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
