"""Writes docs/case_review.md: the hand-written cases in a form a person can read.

The owner reads the judgement calls (cases with a "review" note) and a sample of the rest.

    python -m eval.review_sheet data/dev
"""

import sys
from pathlib import Path

from eval.cases import load_cases

REVIEW_DOC = Path("docs/case_review.md")


def describe(item: dict) -> str:
    """One item of a proposal in a short readable line."""
    action = item["action"]
    if action == "create":
        where = item.get("parent_id") or item.get("parent_ref") or "top level"
        text = f'new {item["type"]} "{item["title"]}" under {where}'
    elif action in ("link_existing", "duplicate_of"):
        text = f"{action} {item['existing_id']}"
        if item.get("parent_id") or item.get("parent_ref"):
            text += f" under {item.get('parent_id') or item.get('parent_ref')}"
    else:
        text = f"{action} {item['target_id']}"
    skip = ("ref", "action", "type", "title", "parent_id", "parent_ref", "existing_id",
            "target_id", "source_span", "is_suggested", "outcome")  # fmt: skip
    extras = [f"{k}={v}" for k, v in item.items() if k not in skip]
    if item.get("is_suggested"):
        extras.append("suggested")
    return text + (f" ({', '.join(extras)})" if extras else "")


def expected_text(case: dict) -> str:
    expected = case["expected"]
    lines = [f"intent {expected['intent']}"] + [describe(i) for i in expected["items"]]
    lines += [f"new person: {p['name']}" for p in expected.get("new_people", [])]
    lines += [f"asks: {q['question']}" for q in expected.get("clarifications", [])]
    return "<br>".join(lines)


def said_text(case: dict) -> str:
    text = case["input"]
    for answer in (case.get("answers") or {}).values():
        text += f"<br>*answer:* {answer}"
    return text


def table(cases: list[dict], last_column: str) -> list[str]:
    lines = [
        f"| Case | Tree | The user says | Expected | {last_column} |",
        "| --- | --- | --- | --- | --- |",
    ]
    for case in cases:
        note = case.get("review") if last_column == "To decide" else case.get("scoring_note", "")
        lines.append(
            f"| {case['id']} | {case['tree'].removesuffix('_tree')} | {said_text(case)} "
            f"| {expected_text(case)} | {note} |"
        )
    return lines


def build(folder: str) -> str:
    cases = load_cases(folder)
    calls = [c for c in cases if c.get("review")]
    rest = [c for c in cases if not c.get("review")]
    lines = [
        "# Cases to review",
        "",
        "Written by `python -m eval.review_sheet`. Do not edit by hand; change the case files.",
        "",
        f"All {len(cases)} development cases, read from `{folder}`. Every case has passed the",
        "automatic check (`make check-cases`). IDs such as P2 or T51 are nodes of the case's seed",
        "tree in `data/seed_trees/`.",
        "",
        f"## Judgement calls ({len(calls)})",
        "",
        "Each of these follows a rule that could reasonably have gone another way.",
        "Please read all of them.",
        "",
        *table(calls, "To decide"),
        "",
        f"## The other cases ({len(rest)})",
        "",
        "Read a sample. The note says why the answer is what it is.",
        "",
        *table(rest, "Why"),
    ]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    REVIEW_DOC.write_text(build(sys.argv[1] if len(sys.argv) > 1 else "data/dev"))
    print(f"wrote {REVIEW_DOC}")
