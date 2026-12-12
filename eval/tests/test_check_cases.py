"""The case checker must accept the dev set and catch each kind of mistake a person can make."""

import copy

import pytest

from eval.cases import load_cases
from eval.check_cases import check_case

CASES = {c["id"]: c for c in load_cases("data/dev")}


def problems(case_id: str, change) -> str:
    case = copy.deepcopy(CASES[case_id])
    change(case)
    return " | ".join(check_case(case))


def item(case: dict, index: int = 0) -> dict:
    return case["expected"]["items"][index]


@pytest.mark.parametrize("case_id", sorted(CASES))
def test_every_dev_case_is_sound(case_id):
    assert check_case(CASES[case_id]) == []


def test_case_ids_are_unique():
    assert len(CASES) == len(load_cases("data/dev"))


def test_catches_an_id_that_is_not_in_the_tree():
    assert "not in the tree" in problems("c01", lambda c: item(c).update(parent_id="P99"))
    assert "not in the tree" in problems("c19", lambda c: item(c).update(target_id="T999"))
    assert "not in the tree" in problems("c15", lambda c: item(c).update(waiting_on="PE99"))


def test_catches_a_quote_that_is_not_in_the_input():
    assert "is not in the input" in problems(
        "c01", lambda c: item(c).update(source_span="buy a cot")
    )


def test_catches_a_date_nobody_resolved():
    assert "does not come from a rules hint" in problems(
        "c14", lambda c: item(c).update(due="2026-12-17"))  # fmt: skip
    # 09:00 is only added in remind_at and follow_up_at, never in due
    assert "does not come from a rules hint" in problems(
        "c14", lambda c: item(c).update(due="2026-12-16T09:00"))  # fmt: skip


def test_catches_a_hint_with_a_time_nobody_said():
    def add_time(c):
        c["rules_hints"]["dates"][0]["value"] = "2026-12-14T09:00"

    assert "has a time nobody said" in problems("c15", add_time)


def test_catches_a_name_hint_for_part_of_a_title():
    def partial(c):
        c["rules_hints"]["names"] = [{"text": "new bank account", "id": "T88"}]

    assert "not a whole title" in problems("c16", partial)


def test_catches_broken_type_rules():
    assert "must sit under" in problems("c01", lambda c: item(c).update(parent_id="D1"))
    assert "inside a stream can repeat" in problems("c03", lambda c: item(c).update(parent_id="P1"))
    assert "stream has no due date" in problems("c04", lambda c: item(c).update(due="2026-12-14"))
    assert "needs an outcome" in problems("c08", lambda c: item(c).pop("outcome"))
    assert "inbox bucket" in problems("c10", lambda c: item(c).update(gtd_bucket="next_action"))


def test_catches_a_wrong_repeat():
    assert "not a rule the rules module resolved" in problems(
        "c03", lambda c: item(c).update(repeat="FREQ=WEEKLY"))  # fmt: skip
    assert "next occurrence" in problems("c03", lambda c: item(c).update(due="2026-12-14"))


def test_catches_intent_and_items_that_disagree():
    assert "must have no items" in problems("c01", lambda c: c["expected"].update(intent="query"))
    assert "intent update, not capture" in problems(
        "c19", lambda c: c["expected"].update(intent="capture"))  # fmt: skip
    assert "needs a clarification" in problems("c17", lambda c: c["expected"].pop("clarifications"))


def test_catches_updates_that_cannot_be_applied():
    assert "stream cannot be marked done" in problems(
        "c19", lambda c: item(c).update(target_id="S1")
    )
    assert "Inbox cannot be changed" in problems("c19", lambda c: item(c).update(target_id="IN"))


def test_catches_more_than_two_suggestions():
    def suggest_three(c):
        extra = {"ref": "new_8", "action": "create", "type": "task", "parent_ref": "new_1",
                 "title": "Compare annual fees", "is_suggested": True}  # fmt: skip
        c["expected"]["items"] += [extra, {**extra, "ref": "new_9"}]

    assert "suggested items; the limit is 2" in problems("c06", suggest_three)


def test_catches_an_answer_that_uses_something_not_offered():
    assert "not among the candidates" in problems("c25", lambda c: c["candidates"].remove("D4"))


def test_catches_a_context_with_no_hint_and_an_unknown_case_type():
    assert "not among the rules hints" in problems("c01", lambda c: item(c).update(context="calls"))
    assert "unknown case_type" in problems("c01", lambda c: c.update(case_type="misc"))
    assert "no seed tree" in problems("c01", lambda c: c.update(tree="missing_tree"))


def test_catches_a_case_that_breaks_its_schema():
    assert problems("c01", lambda c: c.pop("now")) != ""
    assert problems("c01", lambda c: item(c).pop("is_suggested")) != ""
