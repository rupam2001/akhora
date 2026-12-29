"""Parse the engine's per-turn latency lines and summarise them. Never keeps transcript text."""

from __future__ import annotations

import json
import math
import re
import statistics
import sys
from pathlib import Path

LINE = re.compile(r"Turn (?P<turn>\S+) rev=(?P<rev>\d+) latency: (?P<fields>.*)")
STAGES = ("vad_settle", "vad_decision", "hold", "stt", "llm_first_tts", "tts_ttfa", "e2e")


def parse_line(line: str) -> dict | None:
    match = LINE.search(line)
    if not match:
        return None
    fields = dict(part.split("=", 1) for part in match["fields"].split() if "=" in part)
    record: dict = {"turn": match["turn"], "rev": int(match["rev"]), "status": fields.get("status")}
    for stage in STAGES:
        value = re.fullmatch(r"(\d+(?:\.\d+)?)s", fields.get(stage, ""))
        record[stage] = float(value[1]) if value else None
    return record


def p95(values: list[float]) -> float:
    return sorted(values)[math.ceil(0.95 * len(values)) - 1]


def summarise(records: list[dict], playback_s: float = 0.0) -> dict[str, dict]:
    """Completed turns only. reply_start adds playback delay, which the engine does not count."""
    done = [r for r in records if r["status"] == "completed"]
    columns = {stage: [r[stage] for r in done if r[stage] is not None] for stage in STAGES}
    columns["reply_start"] = [value + playback_s for value in columns["e2e"]]
    return {
        name: {"n": len(v), "median": statistics.median(v), "p95": p95(v)} for name, v in columns.items() if v
    }


def format_summary(summary: dict[str, dict]) -> str:
    rows = [f"{'stage':<14}{'n':>4}{'median':>9}{'p95':>9}"]
    rows += [f"{k:<14}{v['n']:>4}{v['median']:>8.2f}s{v['p95']:>8.2f}s" for k, v in summary.items()]
    return "\n".join(rows)


if __name__ == "__main__":
    lines = [line for name in sys.argv[1:] for line in Path(name).read_text().splitlines()]
    print(format_summary(summarise([json.loads(line) for line in lines])))
