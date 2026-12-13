"""The prompt: fixed instructions and worked examples first, then the request.

The fixed part never changes between requests, so llama.cpp keeps it in its cache and only the
request is read each time. It lives in prompt_files/ as plain text, so the app can use the same
files. instructions.txt condenses docs/decision_rules.md; when a rule changes there, change it
there too. examples.jsonl holds worked examples on their own invented tree, said on Thursday
5 March 2026; none is taken from a test case.
"""

import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from core.types import Hints, Node
from modules.placer.compact import render
from modules.placer.labels import INBOX_LABEL, Labels

PROMPT_DIR = Path(__file__).parent / "prompt_files"
SPLIT_INSTRUCTIONS = (PROMPT_DIR / "split_instructions.txt").read_text().strip()
FORMATS = ("json", "compact")  # how the model writes its answer: JSON, or compact.py's lines


def instructions(answer_format: str = "json") -> str:
    name = "instructions.txt" if answer_format == "json" else "instructions_compact.txt"
    return (PROMPT_DIR / name).read_text().strip()


def tuned_instructions() -> str:
    """The short system text of a fine-tuned model (M4). It learned the rules and the compact
    format from its training data, so it gets neither the full instructions nor examples."""
    return (PROMPT_DIR / "instructions_tuned.txt").read_text().strip()


def answer_text(raw: dict, answer_format: str = "json") -> str:
    """An answer in the raw form, written the way the grammar of that format writes it."""
    if answer_format == "compact":
        return render(raw)
    return json.dumps(raw, ensure_ascii=False)


def examples(answer_format: str = "json") -> list[tuple[str, str]]:
    """(request, answer) pairs. examples.jsonl holds the answers in the raw form."""
    pairs = []
    for line in (PROMPT_DIR / "examples.jsonl").read_text().splitlines():
        if line.strip():
            example = json.loads(line)
            pairs.append((example["request"], answer_text(example["answer"], answer_format)))
    return pairs


INSTRUCTIONS = instructions("json")
EXAMPLES = examples("json")


# --- one request -------------------------------------------------------------------------------


def request_text(
    text: str,
    labels: Labels,
    hints: Hints,
    now: datetime,
    tz: str,
    previous: str | None = None,  # the previous proposal, as answer_text writes it
    answers: dict[str, str] | None = None,
) -> str:
    local = now.astimezone(ZoneInfo(tz))
    lines = [f"Now: {local:%A %Y-%m-%d %H:%M} ({tz})", "Candidates:"]
    for label, node in sorted(labels.nodes.items(), key=lambda kv: (kv[0] == INBOX_LABEL,
                                                                    kv[1].path)):  # fmt: skip
        lines.append(f'{label} {node.type} "{node.path}"{_details(node, labels)}')
    if labels.people:
        lines.append("People: " + ", ".join(
            f"{k} {p.name}" + (f" (also: {', '.join(p.aliases)})" if p.aliases else "")
            for k, p in labels.people.items()
        ))  # fmt: skip
    if labels.dates:
        lines.append("Dates: " + "; ".join(
            f'{k} "{d.text}" = {_date(d.value, d.time_only)}' for k, d in labels.dates.items()
        ))  # fmt: skip
    if labels.repeats:
        lines.append("Repeats: " + "; ".join(
            f'{k} "{r.text}" = {_rule(r.rule)}, next {r.next}' for k, r in labels.repeats.items()
        ))  # fmt: skip
    if hints.contexts:
        lines.append("Contexts: " + "; ".join(f'"{c.text}" -> {c.context}' for c in hints.contexts))
    names = [(n.text, labels.node_label(n.id) or labels.person_label(n.id)) for n in hints.names]
    if any(label for _, label in names):
        lines.append("Names: " + "; ".join(f'"{t}" -> {lb}' for t, lb in names if lb))
    lines.append(f'Message: "{text}"')
    if previous is not None:
        lines.append("Your previous proposal:\n" + previous)
        lines.append("The user's answers: " + json.dumps(answers or {}, ensure_ascii=False))
    return "\n".join(lines)


def _details(node: Node, labels: Labels) -> str:
    bits = []
    if node.aliases:
        bits.append("also: " + ", ".join(node.aliases))
    if node.status != "open":
        bits.append(node.status)
    if node.outcome:
        bits.append(f"outcome: {node.outcome}")
    for field in ("due", "remind_at", "starts_at", "follow_up_at", "defer_until"):
        value = getattr(node, field)
        if value:
            bits.append(f"{field} {value.replace('T', ' ')}")
    if node.waiting_on:
        bits.append(f"waiting on {labels.person_label(node.waiting_on) or 'someone'}")
    if node.repeat:
        bits.append(f"repeats {_rule(node.repeat)}")
    return f" ({'; '.join(bits)})" if bits else ""


_WEEKDAY = {"MO": "Mon", "TU": "Tue", "WE": "Wed", "TH": "Thu", "FR": "Fri", "SA": "Sat",
            "SU": "Sun"}  # fmt: skip


def _date(value: str, time_only: bool | None) -> str:
    if time_only:
        return f"time {value.split('T')[1]} (today, or the item's own day)"
    day = datetime.fromisoformat(value[:10])
    return f"{day:%a} {value.replace('T', ' ')}"


def _rule(rule: str) -> str:
    """FREQ=MONTHLY;BYMONTHDAY=10 -> "monthly on day 10", in words a small model reads well."""
    parts = dict(p.split("=") for p in rule.split(";"))
    every = int(parts.get("INTERVAL", 1))
    unit = {"DAILY": "day", "WEEKLY": "week", "MONTHLY": "month", "YEARLY": "year"}[parts["FREQ"]]
    text = f"every {every} {unit}s" if every > 1 else f"{unit}ly".replace("dayly", "daily")
    if "BYDAY" in parts:
        text += " on " + ", ".join(_WEEKDAY[d] for d in parts["BYDAY"].split(","))
    if "BYMONTHDAY" in parts:
        text += f" on day {parts['BYMONTHDAY']}"
    return text
