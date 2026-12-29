import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app import main
from app.models import Downloader, load_models
from app.scenes import SCENES
from app.voice.engine import VoiceEngine
from app.voice.relay import ALLOWED, LiveSession, opening, read_pace

HEADERS = {main.TOKEN_HEADER: "secret"}


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setattr("app.models.DATA", tmp_path)
    monkeypatch.setattr("app.models.installed", lambda model: None)
    (tmp_path / "index.html").write_text("<p>hello</p>")
    return TestClient(main.create_app("secret", tmp_path))


def test_everything_needs_the_token(client):
    for path in ("/", "/api/system", "/api/scenes", "/api/sessions", "/api/voices"):
        assert client.get(path).status_code == 401
        assert client.get(path, headers=HEADERS).status_code == 200
    with pytest.raises(WebSocketDisconnect) as closed, client.websocket_connect("/api/scenes/small-talk/live"):
        pass
    assert closed.value.code == 4401


def test_system_reports_missing_models(client):
    status = client.get("/api/system", headers=HEADERS).json()
    assert status["models"]["ready"] is False
    assert status["models"]["done_gb"] == 0
    assert status["voice"] == "stopped"
    assert status["voice_step"] is None


def test_live_session_is_refused_until_voice_is_ready(client):
    with pytest.raises(WebSocketDisconnect) as closed:
        with client.websocket_connect("/api/scenes/small-talk/live", headers=HEADERS):
            pass
    assert closed.value.code == 4404


def test_unknown_api_path_is_not_the_page(client):
    assert client.get("/api/nope", headers=HEADERS).status_code == 404


def test_scenes_hide_the_persona(client):
    scenes = client.get("/api/scenes", headers=HEADERS).json()
    assert len(scenes) == len(SCENES)
    assert all("persona" not in scene for scene in scenes)


def test_partner_opens_the_conversation():
    scene = SCENES["job-interview"]
    events = opening(scene.instructions(), "/voices/af_heart.safetensors", LiveSession.cue)
    assert events[0]["session"]["instructions"].startswith("You are Sam")
    assert events[-1] == {"type": "response.create"}
    assert "session.update" not in ALLOWED


def test_progress_counts_partial_files(monkeypatch, tmp_path):
    monkeypatch.setattr("app.models.DATA", tmp_path)
    model = load_models()["tts"]
    blobs = tmp_path / "models" / f"models--{model.repo.replace('/', '--')}" / "blobs"
    blobs.mkdir(parents=True)
    (blobs / "a.incomplete").write_bytes(b"x" * 50_000_000)
    assert Downloader([model]).progress() == {"done_gb": 0.05, "total_gb": 0.39}


def test_failed_download_is_reported(monkeypatch):
    monkeypatch.setattr("app.models.installed", lambda model: None)
    monkeypatch.setattr("app.models.time.sleep", lambda seconds: None)
    monkeypatch.setattr("app.models.download", lambda model, cache: (_ for _ in ()).throw(OSError("offline")))
    downloader = Downloader([load_models()["tts"]])
    downloader._run()
    assert "internet connection" in downloader.error


def test_model_never_sees_text_written_to_the_user():
    for scene in SCENES.values():
        assert scene.scenario not in scene.instructions()
        assert scene.goal not in scene.instructions()


def test_long_install_path_gets_a_short_copy_of_the_speech_data(monkeypatch, tmp_path):
    import espeakng_loader

    from app.voice.engine_process import shorten_espeak_path

    long = tmp_path / ("x" * 160) / "espeak-ng-data"
    long.mkdir(parents=True)
    (long / "phontab").write_text("data")
    monkeypatch.setattr(espeakng_loader, "get_data_path", lambda: str(long))
    shorten_espeak_path(tmp_path / "short")
    assert espeakng_loader.get_data_path() == str(tmp_path / "short" / "espeak-ng-data")
    assert (tmp_path / "short" / "espeak-ng-data" / "phontab").exists()


def test_loading_steps_follow_the_engine_log():
    lines = [
        "Loaded Smart Turn v3.2",
        "INFO - Loading Parakeet TDT model: /models/parakeet on mps",
        "INFO - LLM Language Model Handler setup",
        "INFO - Loading Kokoro model: /models/Kokoro on mps",
    ]
    engine, seen = VoiceEngine(), []

    class Process:
        def __init__(self):
            self.stdout = self.lines()

        def lines(self):
            for line in lines:
                yield line
                seen.append(engine.step)
            yield "INFO:     Application startup complete."

        def wait(self):
            engine.state = "stopped"

    engine.state = "starting"
    engine._watch(Process())
    assert seen == [None, "hearing", "thinking", "speaking"]


def test_pace_stays_in_range():
    assert [read_pace(value) for value in ("0.8", 5, 0, None, "fast", "nan")] == [0.8, 1.3, 0.7, 1.0, 1.0, 1.0]
