import asyncio
import json

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app import main
from app.feedback.conversation import Conversation
from app.feedback.lesson import Lesson, lesson_points
from app.scene_writer import EXAMPLE, draft_scene
from app.scenes import SCENES, VOICES
from app.store import Store
from app.voice.relay import LessonSession, LiveSession

HEADERS = {main.TOKEN_HEADER: "secret"}
DRAFT = {
    "title": "Returning a phone", "partner": "Dan", "voice": "am_michael", "summary": "Get a refund.",
    "goal": "Be clear.", "scenario": "Dan works in the shop.", "persona": "You are Dan.", "focus": ["Clarity"],
}
REPORT = {
    "too_short": False, "overall": 60, "parts": {"fillers": 40, "flow": None},
    "skills": [
        {"name": "Structure", "score": 80, "quote": None, "advice": "Keep it."},
        {"name": "Examples", "score": 30, "quote": "It was good", "advice": "Name one result."},
    ],
    "corrections": [{"said": "we was", "better": "we were", "sentence": "So we was late.", "fixed": "So we were late."}],
    "delivery": {"filler_words": {"um": 3}},
}
TURNS = [
    {"speaker": "partner", "text": "Hello?", "interrupted": True},
    {"speaker": "user", "text": "So we was late.", "interrupted": False},
]


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setattr("app.models.DATA", tmp_path)
    monkeypatch.setattr("app.models.installed", lambda model: None)
    return TestClient(main.create_app("secret"), headers=HEADERS)


@pytest.fixture
def store(client, tmp_path):
    return Store(tmp_path / "akhora.db")


def add_session(store, report=REPORT):
    scene = SCENES["job-interview"].model_dump()
    store.save_session("s1", scene, "2026-12-29T10:00:00+00:00", 61.5, TURNS, {"speaking_s": 9.0, "pauses": [2.0]})
    if report:
        store.save_report("s1", report)


def test_custom_scene_can_be_made_changed_and_deleted(client):
    made = client.post("/api/scenes", json=DRAFT).json()
    assert made["custom"] and made["persona"] == "You are Dan."
    assert client.get("/api/scenes").json()[-1]["id"] == made["id"]
    changed = client.put(f"/api/scenes/{made['id']}", json={**DRAFT, "title": "New"}).json()
    assert changed["title"] == "New"
    assert client.delete(f"/api/scenes/{made['id']}").status_code == 204
    assert len(client.get("/api/scenes").json()) == len(SCENES)


def test_bad_scenes_and_starters_are_refused(client):
    for wrong in ({"voice": "../../x"}, {"title": "  "}, {"focus": []}, {"persona": "x" * 3000}):
        assert client.post("/api/scenes", json={**DRAFT, **wrong}).status_code == 422
    assert client.put("/api/scenes/job-interview", json=DRAFT).status_code == 404
    assert client.delete("/api/scenes/job-interview").status_code == 404


def test_sessions_can_be_revisited_and_deleted(client, store):
    add_session(store)
    store.save_lesson("l1", "s1", "2026-12-29T11:00:00+00:00", 30, TURNS)
    [row] = client.get("/api/sessions").json()
    assert (row["title"], row["overall"], row["lessons"]) == ("Job interview", 60, 1)
    full = client.get("/api/sessions/s1").json()
    assert full["turns"] == TURNS and full["lessons"][0]["turns"] == TURNS
    assert "persona" not in full["scene"]
    assert client.delete("/api/sessions/s1").status_code == 204
    assert client.get("/api/sessions/s1").status_code == 404
    assert store._read("SELECT * FROM lessons") == []
    store.save_lesson("l2", "s1", "2026-12-29T11:00:00+00:00", 30, TURNS)  # deleted meanwhile
    assert store._read("SELECT * FROM lessons") == []


def test_saving_again_keeps_the_report(client, store):
    add_session(store)
    add_session(store, report=None)
    assert store.session("s1")["report"]["overall"] == 60


def test_learn_needs_a_report(client, store):
    add_session(store, report=None)
    for path in ("/api/sessions/s1/learn", "/api/sessions/none/learn"):
        with pytest.raises(WebSocketDisconnect) as closed, client.websocket_connect(path):
            pass
        assert closed.value.code == 4404


def test_nothing_is_saved_until_the_user_speaks(client, store):
    session = LiveSession(None, "/none", SCENES["small-talk"], "voice", store)
    session.conversation._put("a", "partner", "Hello!")
    assert asyncio.run(session.save()) is False
    session.conversation._put("b", "user", "Hi, Maya.")
    assert asyncio.run(session.save()) is True
    assert store.session(session.id)["turns"][1] == {"speaker": "user", "text": "Hi, Maya.", "interrupted": False}


def test_a_restored_conversation_scores_the_same():
    talk = Conversation()
    for index, turn in enumerate(TURNS * 4):
        talk._put(str(index), turn["speaker"], turn["text"])
    talk.meter.speaking_s, talk.meter.pauses = 9.0, [2.0]
    again = Conversation.restore(json.loads(json.dumps(talk.saved_turns())), talk.saved_speech())
    assert again.delivery() == talk.delivery() and again.delivery_scores() == talk.delivery_scores()


def test_lesson_covers_the_weakest_skill_first_then_grammar_then_habits():
    assert [point.title for point in lesson_points(REPORT)] == [
        "Examples", "Structure", "Say “So we were late.”", "Fewer filler words",
    ]


def test_lesson_moves_on_only_after_a_good_try(store):
    lesson = Lesson(SCENES["job-interview"].model_dump(), "User: hi\n" * 5000, REPORT)
    assert "Name one result." in lesson.instructions() and len(lesson.instructions()) < 9000
    assert not lesson.heard("Okay.") and not lesson.heard("Why is that better than my answer?")
    assert not lesson.heard("I cut two steps and sales went up.")
    assert lesson.heard("I cut two steps from the checkout and sales went up.")
    assert lesson.heard("First pages were slow, so I removed two steps, and in the end we sold ten percent more.")
    assert not lesson.heard("So we was late.")
    assert lesson.heard("So we were late.")
    assert not lesson.heard("Um, I led the whole project for a year.")
    assert not lesson.heard("I um led the whole project for a year.")
    assert lesson.heard("Um, I led the whole project for a year.")  # three tries are enough
    assert "Every point is finished" in lesson.instructions()
    assert not lesson.heard("Thank you, that helped me a lot today.")


def test_lesson_reads_a_saved_session(store):
    add_session(store)
    assert "So we was late." in LessonSession(None, "/none", store.session("s1"), "v", store).instructions


def test_scene_writer_reads_the_model_and_gives_up_cleanly():
    good = EXAMPLE.split("\n", 1)[1]

    async def ask(system, question, tokens, replies=["USER: a customer\nAI: a shop assistant", "TITLE: Half", good]):
        return replies.pop(0)

    draft = asyncio.run(draft_scene(ask, "return a phone"))
    assert draft.partner == "Daniel" and draft.voice in VOICES and len(draft.focus) == 3

    async def nonsense(system, question, tokens):
        return "Sure!"

    assert asyncio.run(draft_scene(nonsense, "x y z")) is None
