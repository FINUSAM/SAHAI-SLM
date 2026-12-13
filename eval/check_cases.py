"""Checks every test case against its schema, its seed tree and the decision rules.

A hand-written case can be wrong in ways a person misses: an ID that is not in the tree, a
quote that is not in the input, a date nobody said. This catches those. It cannot judge
whether a case is the *right* answer; cases marked with "review" are for the owner to read.

    python -m eval.check_cases data/dev
"""

import re
import sys
from collections import Counter

from core.config import stand_ins
from core.contracts import schema_errors
from core.pipeline import Engine, build_engine
from core.text import contains_words, said
from core.tree_rules import CAN_BE_DONE, node_errors
from core.types import TIME_FIELDS, UPDATE_ACTIONS, Node
from eval.case_types import SLUGS
from eval.cases import load_cases, tree_path

DEFAULT_TIME = "T09:00"  # added to a date-only value in these fields
DEFAULT_TIME_FIELDS = ("remind_at", "follow_up_at")
MAX_SUGGESTED = 2


def check_case(case: dict) -> list[str]:
    """Everything wrong with one case. Empty when it is sound."""
    problems = schema_errors("dev_case", case)
    if problems:
        return problems  # the rest assumes the shape is right
    if case["case_type"] not in SLUGS:
        problems.append(f"unknown case_type {case['case_type']!r}")
    if not tree_path(case["tree"]).exists():
        return [*problems, f"no seed tree called {case['tree']!r}"]

    tree = _Tree(build_engine(stand_ins(seed_tree=str(tree_path(case["tree"])))))
    everything_said = said(case["input"], case.get("answers"))
    expected = case["expected"]

    problems += _hint_problems(case["rules_hints"], everything_said, tree)
    problems += _intent_problems(expected)
    problems += _reference_problems(expected, tree, case.get("candidates"))
    problems += _clarification_round_problems(case)
    for item in expected["items"]:
        where = item["ref"]
        problems += [f"{where}: {p}" for p in _item_problems(item, case, tree, everything_said)]
    return problems


class _Tree:
    """The seed tree of a case, with the lookups the checks need."""

    def __init__(self, engine: Engine):
        self.nodes = {n.id: n for n in engine.tree()}
        self.people = {p.id: p for p in engine.people()}
        self.contexts = {c.name: c for c in engine.contexts()}

    def names(self) -> dict[str, set[str]]:
        """Every whole title, name and alias, folded -> the IDs it belongs to. Two nodes can
        share a title ("Health" the domain and "Health" the stream)."""
        table: dict[str, set[str]] = {}
        for node in self.nodes.values():
            for name in [node.title, *node.aliases]:
                table.setdefault(_fold(name), set()).add(node.id)
        for person in self.people.values():
            for name in [person.name, *person.aliases]:
                table.setdefault(_fold(name), set()).add(person.id)
        return table


def _fold(name: str) -> str:
    """Lower case, punctuation removed: "Kids' school" and "kids school" are one name."""
    return " ".join(re.sub(r"[^\w\s]", " ", name.lower()).split())


# --- hints ------------------------------------------------------------------------------------


def _hint_problems(hints: dict, everything_said: str, tree: _Tree) -> list[str]:
    problems = []
    names = tree.names()
    for hint in hints["dates"] + hints["repeats"] + hints["names"] + hints["contexts"]:
        if not contains_words(everything_said, hint["text"]):
            problems.append(f"hint text {hint['text']!r} is not in the input")
    for hint in hints["dates"]:
        if hint.get("time_only") and "T" not in hint["value"]:
            problems.append(f"date hint {hint['text']!r} is time_only but has no time")
        if "T" in hint["value"] and not any(ch.isdigit() for ch in hint["text"]):
            problems.append(f"date hint {hint['text']!r} has a time nobody said")
    for hint in hints["names"]:
        if hint["id"] not in names.get(_fold(hint["text"]), set()):
            problems.append(
                f"name hint {hint['text']!r} is not a whole title, name or alias of {hint['id']}"
            )
    for hint in hints["contexts"]:
        context = tree.contexts.get(hint["context"])
        if context is None:
            problems.append(f"context hint names unknown context {hint['context']!r}")
        elif hint["text"].lower() not in [context.name, *(a.lower() for a in context.aliases)]:
            problems.append(f"{hint['text']!r} is not a trigger word of {hint['context']!r}")
    return problems


# --- the proposal as a whole ------------------------------------------------------------------


def _intent_problems(expected: dict) -> list[str]:
    problems = []
    intent, items = expected["intent"], expected["items"]
    has_update = any(i["action"] in UPDATE_ACTIONS for i in items)
    if intent in ("query", "feedback", "unclear") and items:
        problems.append(f"intent {intent} must have no items")
    if intent == "unclear" and not expected.get("clarifications"):
        problems.append("intent unclear needs a clarification question")
    if intent == "capture" and has_update:
        problems.append("an input that changes an existing item has intent update, not capture")
    if intent == "update" and items and not has_update:
        problems.append("intent update with items needs at least one update item")
    suggested = sum(1 for i in items if i.get("is_suggested"))
    if suggested > MAX_SUGGESTED:
        problems.append(f"{suggested} suggested items; the limit is {MAX_SUGGESTED}")
    return problems


def _reference_problems(expected: dict, tree: _Tree, candidates: list[str] | None) -> list[str]:
    problems = []
    items = expected["items"]
    refs = Counter(i["ref"] for i in items)
    problems += [f"ref {r} is used twice" for r, n in refs.items() if n > 1]
    person_refs = {p["ref"] for p in expected.get("new_people", [])}
    used_ids = []
    for item in items:
        for key in ("parent_id", "existing_id", "target_id", "blocked_by", "blocks"):
            if item.get(key):
                used_ids.append(item[key])
                if item[key] not in tree.nodes:
                    problems.append(f"{item['ref']}: {key} {item[key]} is not in the tree")
        if item.get("waiting_on"):
            used_ids.append(item["waiting_on"])
            if item["waiting_on"] not in tree.people:
                problems.append(f"{item['ref']}: person {item['waiting_on']} is not in the tree")
        for key in ("parent_ref", "blocked_by_ref"):
            if item.get(key) and (item[key] not in refs or item[key] == item["ref"]):
                problems.append(f"{item['ref']}: {key} {item[key]} is not another item")
        if item.get("waiting_on_ref") and item["waiting_on_ref"] not in person_refs:
            problems.append(f"{item['ref']}: {item['waiting_on_ref']} is not in new_people")
    for question in expected.get("clarifications", []):
        if question.get("ref") and question["ref"] not in refs:
            problems.append(f"a clarification points at {question['ref']}, which is not an item")
    if candidates is not None:
        unknown = [c for c in candidates if c not in tree.nodes and c not in tree.people]
        problems += [f"candidate {c} is not in the tree" for c in unknown]
        # The model can only name what it was offered.
        problems += [
            f"{i} is used in the answer but is not among the candidates"
            for i in sorted(set(used_ids) - set(candidates))
        ]
    return problems


def _clarification_round_problems(case: dict) -> list[str]:
    previous, answers = case.get("previous"), case.get("answers")
    if (previous is None) != (answers is None):
        return ["a clarification round needs both previous and answers"]
    if previous is None:
        return []
    refs = {i["ref"] for i in previous["items"]}
    return [f"answer for {r}, which is not an item of previous" for r in answers if r not in refs]


# --- one item ---------------------------------------------------------------------------------


def _item_problems(item: dict, case: dict, tree: _Tree, everything_said: str) -> list[str]:
    problems = []
    hints = case["rules_hints"]
    span = item.get("source_span")
    if span and not contains_words(everything_said, span):
        problems.append(f"source_span {span!r} is not in the input")
    if item.get("is_suggested") and span and item["action"] != "link_existing":
        problems.append("a suggested item has no source_span, unless it is a suggested move")
    if item.get("context") and item["context"] not in [h["context"] for h in hints["contexts"]]:
        problems.append(f"context {item['context']!r} is not among the rules hints")
    if item.get("repeat"):
        rules = {h["rule"]: h["next"] for h in hints["repeats"]}
        if item["repeat"] not in rules:
            problems.append("repeat is not a rule the rules module resolved")
        elif item.get("due") != rules[item["repeat"]]:
            problems.append("with a repeat, due must be the rule's next occurrence")

    target = tree.nodes.get(item.get("target_id", ""))
    problems += _date_problems(item, hints, target)
    if item["action"] == "create":
        problems += _create_problems(item, case["expected"], tree)
    if target is not None:
        problems += _update_problems(item, target)
    return problems


def _date_problems(item: dict, hints: dict, target: Node | None) -> list[str]:
    """Every date in an item must come from a hint. The model never writes its own."""
    problems = []
    for field in TIME_FIELDS:
        value = item.get(field)
        if value is None:
            continue
        allowed = {h["next"] for h in hints["repeats"]}
        for hint in hints["dates"]:
            allowed.add(hint["value"])
            if field in DEFAULT_TIME_FIELDS and "T" not in hint["value"]:
                allowed.add(hint["value"] + DEFAULT_TIME)
            current = getattr(target, field, None) if target else None
            if hint.get("time_only") and current:
                # "move it to 2 p.m." keeps the item's own day
                allowed.add(current[:10] + hint["value"][10:])
        if value not in allowed:
            problems.append(f"{field} {value} does not come from a rules hint")
    return problems


def _create_problems(item: dict, expected: dict, tree: _Tree) -> list[str]:
    """Type rules for a new item, using the same code the store uses."""
    by_ref = {i["ref"]: i for i in expected["items"]}
    parent = _parent_of(item, by_ref, tree)
    grandparent = None
    if item.get("parent_ref"):
        grandparent = _parent_of(by_ref[item["parent_ref"]], by_ref, tree)
    elif parent is not None and parent.parent_id:
        grandparent = tree.nodes.get(parent.parent_id)
    problems = node_errors(_as_node(item), parent, grandparent)

    if item["type"] == "project" and not item.get("outcome"):
        problems.append("a new project needs an outcome")
    if item["type"] in ("task", "subtask") and parent is not None and parent.type == "inbox":
        if item.get("gtd_bucket") not in ("inbox", "waiting_for", "calendar"):
            problems.append("a task in the Inbox has the inbox bucket")
    if item.get("starts_at") and item.get("gtd_bucket") != "calendar":
        problems.append("an item with starts_at has the calendar bucket")
    return problems


def _update_problems(item: dict, target: Node) -> list[str]:
    problems = []
    action = item["action"]
    if target.type == "inbox":
        problems.append("the Inbox cannot be changed")
    if target.status != "open":
        problems.append(f"the target is already {target.status}")
    if action == "complete" and target.type not in CAN_BE_DONE:
        problems.append(f"a {target.type} cannot be marked done")
    if action in ("reschedule", "hand_over") and target.type not in ("project", "task", "subtask"):
        problems.append(f"a {target.type} cannot be given a time or handed over")
    return problems


def _parent_of(item: dict, by_ref: dict, tree: _Tree) -> Node | None:
    if item.get("parent_id"):
        return tree.nodes.get(item["parent_id"])
    if item.get("parent_ref") in by_ref:
        return _as_node(by_ref[item["parent_ref"]])
    return None


def _as_node(item: dict) -> Node:
    """A new item as the node it would become, enough for the type rules."""
    return Node(
        id=item["ref"], type=item["type"], parent_id=item.get("parent_id"), title=item["title"],
        status="open", path="", created_at="", updated_at="",
        outcome=item.get("outcome"), gtd_bucket=item.get("gtd_bucket"), due=item.get("due"),
        repeat=item.get("repeat"), repeat_from=item.get("repeat_from"),
    )  # fmt: skip


# --- command line ------------------------------------------------------------------------------


def main(folder: str) -> int:
    cases = load_cases(folder)
    ids = Counter(c.get("id") for c in cases)
    bad = 0
    for case_id, count in ids.items():
        if count > 1:
            print(f"{case_id}: this id is used {count} times")
            bad += 1
    for case in cases:
        problems = check_case(case)
        if problems:
            bad += 1
            print(f"{case.get('id', '?')}:")
            for problem in problems:
                print(f"  - {problem}")
    to_review = [c["id"] for c in cases if c.get("review")]
    print(f"{len(cases)} cases checked, {bad} with problems, {len(to_review)} marked for review")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "data/dev"))
