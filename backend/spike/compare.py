"""Compare language models on speed, memory and the app's own coaching prompts.

    uv run python -m spike.compare REPO REVISION
"""

from __future__ import annotations

import asyncio
import json
import statistics
import sys
import time

import mlx.core as mx
from huggingface_hub import snapshot_download
from mlx_lm import load, stream_generate

from app.feedback.coach import write_report
from app.feedback.conversation import Conversation
from app.feedback.grammar import check_grammar
from app.scenes import SCENES

CORRECT = [
    "I've been working here for five years, and I really enjoy it.",
    "We shipped the new checkout in March, and complaints dropped by half.",
    "If I were in your position, I'd ask the team first.",
    "She doesn't usually work on Fridays, so I covered for her.",
    "There were fewer errors after we changed the form.",
    "I'd rather talk about it now than wait until next week.",
    "The data was wrong, so we had to start again.",
    "Honestly, I wasn't sure which option was better.",
    "He's the person who taught me how to run a meeting.",
    "By the time I joined, they had already hired two engineers.",
    "I look forward to hearing what you think.",
    "Neither of the plans was cheap, but one was quicker.",
]
WRONG = [
    "I have did this job since five years.",
    "We was building a checkout and it have many problem.",
    "She don't likes to work on weekend.",
    "Yesterday I go to the office and speak with my manager.",
    "He explained me the problem very good.",
    "I am agree with this decision because it is more better.",
    "There is many people which want this feature.",
    "I didn't knew that the client was waiting since Monday.",
]
ASKED = [
    "Hi there, I'm Sam. What role are you applying for?",
    "What was the hardest decision you made there?",
    "What changed because of it?",
]
STRONG = [
    "I'm applying for the product manager role. I've led the payments team at a small shop for five years.",
    "Last spring one in five customers left at checkout. I had to choose between a redesign and fixing the address "
    "form. I watched twelve customers try to pay, and nine got stuck on the address, so I chose the form.",
    "Within a month, the share of customers who left fell from twenty percent to eleven percent, and support calls "
    "about payment dropped by half. We used the time we saved to start the redesign.",
]
WEAK = [
    "I am applying for the product manager role. I have did this job since five years.",
    "So we was building a checkout and it have many problem.",
    "I think it was good, you know, everyone was happy.",
]


def talk(answers: list[str]) -> Conversation:
    turns = [
        {"speaker": speaker, "text": text}
        for asked, answered in zip(ASKED, answers, strict=True)
        for speaker, text in (("partner", asked), ("user", answered))
    ]
    seconds = sum(len(answer.split()) for answer in answers) / 2.4
    return Conversation.restore(turns, {"speaking_s": seconds, "pauses": []})


async def compare(repo: str, revision: str) -> dict:
    folder = snapshot_download(repo, revision=revision, local_files_only=True)
    model, tokenizer = load(folder)

    def run(messages: list[dict], tokens: int) -> tuple[str, float, float]:
        prompt = tokenizer.apply_chat_template(messages, add_generation_prompt=True, enable_thinking=False)
        started, first, text, last = time.perf_counter(), None, "", None
        for last in stream_generate(model, tokenizer, prompt, max_tokens=tokens):
            text += last.text
            # The voice can start once the first sentence is complete.
            if first is None and text.rstrip().endswith((".", "?", "!")):
                first = time.perf_counter() - started
        return text, first or time.perf_counter() - started, last.generation_tps

    async def ask(system: str, question: str, tokens: int) -> str:
        return run([{"role": "system", "content": system}, {"role": "user", "content": question}], tokens)[0]

    scene = SCENES["job-interview"]
    first_sentence, speeds, replies = [], [], []
    for answers in (WEAK, STRONG) * 3:
        messages = [{"role": "system", "content": scene.instructions()}, {"role": "user", "content": "(Begin.)"}]
        for asked, answered in zip(ASKED, answers, strict=True):
            messages += [{"role": "assistant", "content": asked}, {"role": "user", "content": answered}]
        text, first, speed = run(messages, 80)
        first_sentence.append(first)
        speeds.append(speed)
        replies.append(text)

    false_alarms = await check_grammar(ask, CORRECT)
    caught = await check_grammar(ask, WRONG)

    async def progress(percent: int, step: str) -> None:
        pass

    reports = {}
    started = time.perf_counter()
    for name, answers in (("strong", STRONG), ("weak", WEAK)):
        reports[name] = await write_report(ask, scene, talk(answers), progress)
    return {
        "model": repo,
        "first_sentence_s": round(statistics.median(first_sentence[1:]), 2),
        "slowest_s": round(max(first_sentence[1:]), 2),
        "tokens_per_s": round(statistics.median(speeds)),
        "peak_gb": round(mx.get_peak_memory() / 1e9, 1),
        "report_s": round((time.perf_counter() - started) / 2, 1),
        "false_alarms": [(c["said"], c["better"]) for c in false_alarms or []],
        "wrong_sentences_caught": f"{len({c['sentence'] for c in caught or []})}/{len(WRONG)}",
        "strong": reports["strong"]["parts"],
        "weak": reports["weak"]["parts"],
        "overall": (reports["strong"]["overall"], reports["weak"]["overall"]),
        "sample_reply": replies[1],
        "sample_summary": reports["weak"]["summary"],
        "sample_advice": [skill["advice"] for skill in reports["weak"]["skills"]],
        "quotes_found": sum(bool(s["quote"]) for r in reports.values() for s in r["skills"]),
    }


if __name__ == "__main__":
    print(json.dumps(asyncio.run(compare(*sys.argv[1:3])), indent=1, ensure_ascii=False))
