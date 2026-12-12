"""Compares a proposal with the expected one. Structure only: wording is judged by hand.

Each case gets a yes or no on every check below. A case passes when all of them are yes.
"""

from collections import defaultdict

from core.contracts import schema_errors
from core.types import TIME_FIELDS

CHECKS = (
    "valid",  # the output matches the contract
    "intent",  # capture, update, query, feedback or unclear
    "split",  # the right number of items
    "placement",  # each item has the right action, type and parent or target
    "fields",  # bucket, context, links between tasks, repeat
    "dates",  # the right date in the right field of the right item
    "people",  # who the item waits on; new people
    "suggested",  # stated and suggested items kept apart
    "questions",  # asked where a question was needed, and only there
)


def score(expected: dict, actual: dict) -> dict[str, bool]:
    """One yes or no per check, for one case."""
    pairs, all_placed = _pair_items(expected["items"], actual["items"])
    return {
        "valid": not schema_errors("proposal", actual),
        "intent": expected["intent"] == actual["intent"],
        "split": len(expected["items"]) == len(actual["items"]),
        "placement": all_placed,
        "fields": all_placed and all(_same(e, a, _OTHER_FIELDS) for e, a in pairs),
        "dates": all_placed and all(_same(e, a, TIME_FIELDS) for e, a in pairs),
        "people": all_placed
        and all(_same(e, a, ("waiting_on",)) and _both_or_neither(e, a, "waiting_on_ref")
                for e, a in pairs)
        and len(expected.get("new_people", [])) == len(actual.get("new_people", [])),
        "suggested": all_placed and all(_suggested(e) == _suggested(a) for e, a in pairs),
        "questions": _questions(expected) == _questions(actual),
    }  # fmt: skip


_OTHER_FIELDS = ("gtd_bucket", "context", "blocked_by", "blocks", "repeat", "repeat_from")


def _pair_items(expected: list[dict], actual: list[dict]) -> tuple[list[tuple[dict, dict]], bool]:
    """Match each expected item to an actual item that sits in the same place.

    Returns the matched pairs and whether every item on both sides found a partner.
    Items are matched by place, not by ref or order, because a model may number them differently.
    """
    waiting = defaultdict(list)
    for item in actual:
        waiting[_place(item, actual)].append(item)
    pairs = []
    for item in expected:
        partners = waiting[_place(item, expected)]
        if partners:
            pairs.append((item, partners.pop(0)))
    return pairs, len(pairs) == len(expected) == len(actual)


def _place(item: dict, siblings: list[dict]) -> tuple:
    """Where an item sits: its action, type and parent or target.

    A parent that is itself a new item is described by that item's own place, so two
    proposals agree even when their refs differ.
    """
    parent = item.get("parent_id")
    if item.get("parent_ref"):
        new_parent = next((s for s in siblings if s["ref"] == item["parent_ref"]), None)
        parent = ("new", _place(new_parent, siblings)) if new_parent else ("new", None)
    blocker = item.get("blocked_by_ref")
    if blocker:
        new_blocker = next((s for s in siblings if s["ref"] == blocker), None)
        blocker = _place(new_blocker, siblings) if new_blocker else None
    return (item["action"], item.get("type"), parent, item.get("existing_id"),
            item.get("target_id"), blocker)  # fmt: skip


def _same(expected: dict, actual: dict, fields: tuple[str, ...]) -> bool:
    return all(expected.get(f) == actual.get(f) for f in fields)


def _both_or_neither(expected: dict, actual: dict, field: str) -> bool:
    return (field in expected) == (field in actual)


def _suggested(item: dict) -> bool:
    return bool(item.get("is_suggested"))


def _questions(proposal: dict) -> tuple[int, int]:
    """How many questions are about one item, and how many about the whole input."""
    questions = proposal.get("clarifications", [])
    about_items = sum(1 for q in questions if q.get("ref"))
    return about_items, len(questions) - about_items
