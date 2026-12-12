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
from modules.placer.labels import INBOX_LABEL, Labels

PROMPT_DIR = Path(__file__).parent / "prompt_files"
INSTRUCTIONS = (PROMPT_DIR / "instructions.txt").read_text().strip()
SPLIT_INSTRUCTIONS = (PROMPT_DIR / "split_instructions.txt").read_text().strip()


def _examples() -> list[tuple[str, str]]:
    """(request, answer) pairs. The answer is written the way the grammar writes it."""
    pairs = []
    for line in (PROMPT_DIR / "examples.jsonl").read_text().splitlines():
        if line.strip():
            example = json.loads(line)
            pairs.append((example["request"], json.dumps(example["answer"], ensure_ascii=False)))
    return pairs


EXAMPLES = _examples()


# --- one request -------------------------------------------------------------------------------


def request_text(
    text: str,
    labels: Labels,
    hints: Hints,
    now: datetime,
    tz: str,
    previous: dict | None = None,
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
        lines.append("Your previous proposal: " + json.dumps(previous, ensure_ascii=False))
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
