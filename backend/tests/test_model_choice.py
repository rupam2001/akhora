import pytest

from app import model_choice
from app.model_choice import AUTO, TOO_SLOW_S, ModelChoice
from app.models import Model

SMALL, MIDDLE, LARGE = (
    Model(role=role, repo=role, revision="", licence="", size_gb=1, label=role, min_memory_gb=gb)
    for role, gb in (("small", 8), ("middle", 16), ("large", 24))
)
SPEECH = Model(role="stt", repo="stt", revision="", licence="", size_gb=1)
SLOW, QUICK = [TOO_SLOW_S + 0.5], [0.4]


@pytest.fixture
def choose(tmp_path):
    models = {model.role: model for model in (LARGE, SPEECH, SMALL, MIDDLE)}
    return lambda memory=24: ModelChoice(models, tmp_path / "model.json", memory)


@pytest.mark.parametrize(("memory", "expected"), [(4, SMALL), (8, SMALL), (18, MIDDLE), (24, LARGE), (64, LARGE)])
def test_memory_picks_the_first_model(choose, memory, expected):
    assert choose(memory).wanted() is expected


def test_a_slow_model_steps_down_and_is_remembered(choose):
    choice = choose()
    choice.record("large", SLOW)
    assert choice.wanted() is MIDDLE
    assert choose().wanted() is MIDDLE
    choice.record("middle", SLOW)
    choice.record("small", SLOW)
    assert choice.wanted() is SMALL


def test_a_slow_model_gets_another_chance(choose, monkeypatch):
    choice = choose()
    choice.record("large", SLOW)
    later = model_choice.time.time() + model_choice.FORGET_AFTER_S + 1
    monkeypatch.setattr(model_choice.time, "time", lambda: later)
    assert choice.wanted() is LARGE


def test_the_users_pick_wins_even_when_slow(choose):
    choice = choose()
    choice.choose("large")
    choice.record("large", SLOW)
    assert choose().wanted() is LARGE
    choice.choose(AUTO)
    assert choose().wanted() is MIDDLE


def test_an_installed_model_is_used_until_the_wanted_one_arrives(choose):
    choice = choose()
    assert choice.usable([]) is LARGE
    assert choice.usable([SMALL, MIDDLE]) is MIDDLE
    assert choice.usable([SMALL, MIDDLE, LARGE]) is LARGE
    choice.record("large", SLOW)
    assert choice.usable([LARGE]) is LARGE


@pytest.mark.parametrize("text", ["", "[]", '{"choice": "gone", "speeds": {}}', '{"choice": "auto", "speeds": {"large": 3}}'])
def test_a_damaged_file_is_ignored(choose, tmp_path, text):
    (tmp_path / "model.json").write_text(text)
    assert choose().wanted() is LARGE
