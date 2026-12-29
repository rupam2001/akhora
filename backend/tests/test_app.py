from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app import main
from app.models import Downloader, load_models
from app.scenes import SCENES
from app.voice.engine import DELAY, VoiceEngine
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


def test_progress_counts_bytes_not_yet_on_disk(monkeypatch, tmp_path):
    monkeypatch.setattr("app.models.DATA", tmp_path)
    downloader = Downloader([load_models()["tts"]])
    seen = []

    def download(model, cache, counters):
        counters.append(SimpleNamespace(n=200_000_000))
        seen.append(downloader.progress()["done_gb"])

    monkeypatch.setattr("app.models.download", download)
    downloader._run()
    assert seen == [0.2]


def test_failed_download_is_reported(monkeypatch):
    monkeypatch.setattr("app.models.installed", lambda model: None)
    monkeypatch.setattr("app.models.time.sleep", lambda seconds: None)
    monkeypatch.setattr("app.models.download", lambda model, cache, counters: (_ for _ in ()).throw(OSError("offline")))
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


def test_torch_cache_stays_out_of_the_app(monkeypatch, tmp_path):
    from torch._inductor.runtime import cache_dir_utils

    from app.voice.engine_process import move_torch_cache

    monkeypatch.setattr(cache_dir_utils, "cache_dir", cache_dir_utils.cache_dir)
    monkeypatch.setenv("TORCHINDUCTOR_CACHE_DIR", "/read-only/app/tmp")
    move_torch_cache(tmp_path)
    assert cache_dir_utils.cache_dir() == str(tmp_path / "torch-cache")
    assert (tmp_path / "torch-cache").is_dir()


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
    engine._process = Process()
    engine._watch(engine._process)
    assert seen == [None, "hearing", "thinking", "speaking"]


class FakeEngine:
    """Starts at once, and reports the speed it is given."""

    speed = {}

    def __init__(self):
        self.state, self.step, self.delays, self.speed_check, self.started = "stopped", None, [], None, []

    def start(self, paths, check_speed=False):
        self.state = "ready"
        self.started.append(paths["fast"].name)
        self.speed_check = self.speed.get(paths["fast"].name, 0.4) if check_speed else None

    def stop(self):
        self.state = "stopped"


@pytest.fixture
def computer(monkeypatch, tmp_path):
    """A computer with the given models on disk."""

    def build(on_disk, speed=None, memory=24):
        engine = FakeEngine()
        engine.speed = speed or {}
        monkeypatch.setattr("app.models.DATA", tmp_path)
        monkeypatch.setattr("app.main.memory_gb", lambda: memory)
        monkeypatch.setattr("app.main.VoiceEngine", lambda: engine)
        monkeypatch.setattr("app.models.installed", lambda m: tmp_path / m.role if m.role in on_disk else None)
        client = TestClient(main.create_app("secret"), headers=HEADERS)
        return client, engine, lambda: client.get("/api/system").json()["language"]

    return build


SPEECH = ("stt", "tts")


def test_first_start_measures_and_steps_down_when_slow(computer):
    _, engine, language = computer({*SPEECH, "fast", "fast_large"}, {"fast_large": 0.6}, memory=32)
    language()
    assert language()["active"] == "fast"
    language()
    assert engine.started == ["fast_large", "fast"]
    assert language()["recommended"] == "fast"


def test_a_missing_recommended_model_never_blocks_start(computer):
    _, engine, language = computer({*SPEECH, "fast"}, memory=32)
    status = language()
    assert (status["active"], status["recommended"], engine.started) == ("fast", "fast_large", ["fast"])


def test_choosing_a_model_restarts_the_engine(computer):
    client, engine, language = computer({*SPEECH, "fast_light", "fast"})
    language()
    language()
    assert client.put("/api/system/model", json={"role": "fast_light"}).status_code == 204
    assert client.put("/api/system/model", json={"role": "fast_light"}).status_code == 204
    assert engine.started == ["fast", "fast_light"]
    assert client.put("/api/system/model", json={"role": "deep"}).status_code == 404
    assert client.post("/api/system/models/deep/download").status_code == 404


def test_only_completed_spoken_replies_count_as_speed():
    line = "INFO Turn turn_1 rev=4 latency: stt=0.06s llm=0.75s llm_first_tts=0.75s e2e=1.18s status={} source={} response_key=a"
    found = [DELAY.search(line.format(*kind)) for kind in (("completed", "speech"), ("cancelled", "speech"), ("completed", "client"))]
    assert [bool(match) for match in found] == [True, False, False]
    assert found[0][1] == "0.75"


def test_pace_stays_in_range():
    assert [read_pace(value) for value in ("0.8", 5, 0, None, "fast", "nan")] == [0.8, 1.3, 0.7, 1.0, 1.0, 1.0]
