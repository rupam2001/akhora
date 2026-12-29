import asyncio

from app.feedback import scores
from app.feedback.coach import rate_answer, read_lines, write_report
from app.feedback.conversation import Conversation
from app.feedback.grammar import check_grammar, differences, tidy
from app.feedback.speech import SpeechMeter, count_fillers
from app.scenes import SCENES


def feed(meter, seconds, loudness):
    for _ in range(round(seconds / 0.02)):
        meter.feed(loudness)


def test_long_pauses_count_but_short_ones_and_the_partners_turn_do_not():
    meter = SpeechMeter()
    feed(meter, 5, 0.2)  # the partner's own voice
    meter.set_partner_speaking(False)
    feed(meter, 1, 0.001)
    feed(meter, 3, 0.1)
    feed(meter, 0.5, 0.001)
    feed(meter, 3, 0.1)
    feed(meter, 2, 0.001)
    feed(meter, 2, 0.1)
    meter.set_partner_speaking(True)
    feed(meter, 4, 0.2)
    assert [round(pause) for pause in meter.pauses] == [2]
    assert 8 < meter.speaking_s < 9


def test_a_slow_start_is_a_pause():
    meter = SpeechMeter()
    meter.set_partner_speaking(False)
    feed(meter, 6, 0.001)
    feed(meter, 1, 0.1)
    assert [round(pause) for pause in meter.pauses] == [6]


def test_steady_background_noise_is_not_speech():
    meter = SpeechMeter()
    meter.set_partner_speaking(False)
    feed(meter, 60, 0.005)
    assert meter.speaking_s == 0


def test_fillers():
    found = count_fillers("Um, I was, like, uh, leading it, you know. I like the summer and her umbrella. Ummm.")
    assert found == {"um": 2, "uh": 1, "like": 1, "you know": 1}


def test_scores_move_the_right_way():
    assert scores.pace_score(140) == 100
    assert scores.pace_score(80) < scores.pace_score(110) < 100
    assert scores.pace_score(230) < 100
    assert scores.flow_score(0, 60) == 100 > scores.flow_score(2, 60)
    assert scores.filler_score(6, 100) < scores.filler_score(1, 100)
    assert scores.overall({"answers": None, "grammar": None, "pace": 80, "flow": None, "fillers": None}) == 80
    assert scores.overall({"answers": None}) is None


def talk():
    conversation = Conversation()
    for item, kind, text in (
        ("a", "response.output_audio_transcript.done", "What did you build?"),
        ("b", "conversation.item.input_audio_transcription.completed", "We was building a checkout for small shops and it raised payments by eight percent in only six weeks after the launch."),
    ):
        conversation.follow({"type": kind, "item_id": item, "transcript": text})
    return conversation


def scripted(*replies):
    left = list(replies)

    async def ask(system, question, tokens):
        return left.pop(0)

    return ask


async def silent(percent, step):
    pass


def test_report_keeps_only_real_quotes_and_mistakes():
    skill = 'SCORE: 8/10\nQUOTE: "raised payments by eight percent"\nADVICE: Say "how" you did it.'
    invented = "**SCORE:** 6\n**QUOTE:** I doubled revenue\n**ADVICE:** Be clear."
    ask = scripted(
        skill,
        "I cannot do that",
        skill,
        invented,
        invented,
        "1. We were building a checkout for small shops and it raised payments by eight percent in only six weeks "
        "after the launch.",
        "SUMMARY: Good.",
        "Practise.",
    )
    report = asyncio.run(write_report(ask, SCENES["job-interview"], talk(), silent))
    assert [entry["score"] for entry in report["skills"]] == [80, 80, 60]
    assert report["skills"][0]["quote"] == "raised payments by eight percent"
    assert report["skills"][0]["advice"] == 'Say "how" you did it.'
    assert report["skills"][2]["quote"] is None
    assert [entry["said"] for entry in report["corrections"]] == ["We was building"]
    assert 0 < report["overall"] <= 100
    assert (report["summary"], report["next_drill"]) == ("Good.", "Practise.")


def test_short_sessions_are_not_scored():
    assert asyncio.run(write_report(scripted(), SCENES["job-interview"], Conversation(), silent)) == {"too_short": True}


def test_live_rating_feeds_the_score():
    conversation = talk()
    item, asked, answered = conversation.unrated_answer()
    assert asked == "What did you build?"
    rating = asyncio.run(rate_answer(scripted("ANSWER: 7 (clear)\nGRAMMAR: 5/10"), asked, answered))
    conversation.ratings[item] = (rating.answer, rating.grammar)
    assert conversation.unrated_answer() is None
    assert conversation.live_score()["parts"]["answers"] == 70


def test_interrupted_reply_keeps_only_heard_words():
    conversation = talk()
    conversation.follow({"type": "conversation.item.retrieved", "item": {"id": "a", "content": [{"transcript": "What did"}]}})
    assert conversation.turns["a"] == ("partner", "What did")


def test_grammar_differences():
    assert differences("Um, she have two childs.", "She has two children.") == [("she have two childs", "She has two children")]
    assert differences("I'm here, you know, and it's good.", "I am here and it's good.") == []
    assert differences("So I went home.", "I went home.") == []
    assert differences("I look forward to meet you.", "I look forward to meeting you.") == [("to meet you", "to meeting you")]
    assert differences("It was bad and slow for us.", "Our experience proved poor throughout.") == []


def test_a_failed_grammar_check_is_not_a_perfect_score():
    assert asyncio.run(check_grammar(scripted("Sorry?"), ["We was late."])) is None
    assert asyncio.run(check_grammar(scripted("1. We were late."), ["We were late."])) == []


def test_quote_marks_inside_advice_survive():
    assert read_lines('ADVICE: Say "we fixed it."\nQUOTE: "I fixed it."') == {"advice": 'Say "we fixed it."', "quote": "I fixed it."}


def test_corrected_sentence_is_ready_to_say():
    assert tidy("Um, I am applying for the, uh, manager role.") == "I am applying for the manager role."
    assert tidy("so, um, we were late, you know.") == "So we were late."
