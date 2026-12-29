import pytest

from app.models import load_models, named_link
from spike.latency import parse_line, summarise
from spike.talk import build_command, parse_args

LINE = (
    "INFO - Turn turn_3 rev=0 latency: stt=0.18s llm=1.24s llm_first_tts=0.42s llm_total=1.24s llm_rounds=1 "
    "tts_ttfa=0.12s e2e=2.01s vad_settle=0.61s vad_decision=0.36s hold=n/a smart_turn_status=complete "
    "status=completed mlx_lock_wait=0.02s[ParakeetSTT-Progressive:0.02s]"
)


def test_parse_line():
    record = parse_line(LINE)
    assert record["turn"] == "turn_3"
    assert (record["e2e"], record["stt"], record["hold"]) == (2.01, 0.18, None)
    assert parse_line("User: my turn was long") is None


def test_summary_skips_cancelled_turns_and_adds_playback():
    done = [{**parse_line(LINE), "e2e": value} for value in (1.0, 1.2, 3.0)]
    cut = {**parse_line(LINE), "e2e": 9.0, "status": "cancelled"}
    summary = summarise([*done, cut], playback_s=0.1)
    assert summary["e2e"] == {"n": 3, "median": 1.2, "p95": 3.0}
    assert summary["reply_start"]["median"] == pytest.approx(1.3)
    assert "hold" not in summary


def test_models_file_is_pinned():
    assert {"fast", "deep", "stt", "tts"} <= load_models().keys()


def test_unpinned_revision_is_rejected(tmp_path):
    path = tmp_path / "models.yaml"
    path.write_text("fast: {repo: a/b, revision: main, licence: mit, size_gb: 1}")
    with pytest.raises(ValueError, match="fast"):
        load_models(path)


def test_echo_cancellation_is_off_only_with_headphones():
    paths = {"stt": "s", "fast": "f", "tts": "t"}
    assert "--echo-cancellation" in build_command(parse_args([]), paths)
    assert "--echo-cancellation" not in build_command(parse_args(["--headphones"]), paths)


def test_named_link_follows_a_changed_revision(tmp_path):
    model = load_models()["stt"]
    for revision in ("old", "new"):
        (tmp_path / revision).mkdir()
        link = named_link(model, tmp_path / revision, tmp_path / "links")
        assert link.name == "parakeet-tdt-0.6b-v3"
        assert link.resolve() == (tmp_path / revision).resolve()
