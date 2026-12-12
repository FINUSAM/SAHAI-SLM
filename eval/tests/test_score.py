"""The scorer must say yes to a correct answer and no, on the right check, to each kind of mistake."""

import copy

import pytest

from eval.cases import load_cases
from eval.score import CHECKS, score

CASES = {c["id"]: c for c in load_cases("data/dev")}


def failed(case_id: str, change) -> set[str]:
    """Apply `change` to a copy of the expected answer and return the checks that fail."""
    expected = CASES[case_id]["expected"]
    actual = copy.deepcopy(expected)
    change(actual)
    return {check for check, ok in score(expected, actual).items() if not ok}


@pytest.mark.parametrize("case_id", sorted(CASES))
def test_the_expected_answer_passes_every_check(case_id):
    expected = CASES[case_id]["expected"]
    assert score(expected, copy.deepcopy(expected)) == dict.fromkeys(CHECKS, True)


def test_wrong_intent():
    assert failed("c18", lambda a: a.update(intent="capture")) == {"intent"}


def test_wrong_parent_is_a_placement_mistake():
    def wrong_parent(a):
        a["items"][0]["parent_id"] = "S2"

    assert "placement" in failed("c01", wrong_parent)
    assert "split" not in failed("c01", wrong_parent)


def test_wrong_type_and_wrong_target_are_placement_mistakes():
    assert "placement" in failed("c04", lambda a: a["items"][0].update(type="project"))
    assert "placement" in failed("c19", lambda a: a["items"][0].update(target_id="T40"))
    assert "placement" in failed("c09", lambda a: a["items"][0].update(existing_id="T40"))


def test_missing_or_extra_item_is_a_split_mistake():
    assert {"split", "placement"} <= failed("c05", lambda a: a["items"].pop())
    assert {"split", "placement"} <= failed("c01", lambda a: a["items"].append(dict(a["items"][0])))


def test_date_in_the_wrong_field_or_with_the_wrong_value():
    def due_instead_of_reminder(a):
        a["items"][0]["due"] = a["items"][0].pop("remind_at")

    assert failed("c13", due_instead_of_reminder) == {"dates"}
    assert failed("c11", lambda a: a["items"][0].update(remind_at="2026-12-14T09:00")) == {"dates"}
    assert failed("c01", lambda a: a["items"][0].update(due="2026-12-14")) == {"dates"}


def test_bucket_context_repeat_and_links_are_field_mistakes():
    assert failed("c15", lambda a: a["items"][0].update(gtd_bucket="next_action")) == {"fields"}
    assert failed("c11", lambda a: a["items"][0].pop("context")) == {"fields"}
    assert failed("c03", lambda a: a["items"][0].pop("repeat")) == {"fields"}
    assert failed("c16", lambda a: a["items"][0].pop("blocked_by")) == {"fields"}


def test_people():
    assert failed("c15", lambda a: a["items"][0].pop("waiting_on")) == {"people"}
    assert "people" in failed("c37", lambda a: a.pop("new_people"))


def test_stated_and_suggested_kept_apart():
    assert failed("c01", lambda a: a["items"][0].update(is_suggested=True)) == {"suggested"}


def test_questions_asked_or_missed():
    assert failed("c10", lambda a: a.pop("clarifications")) == {"questions"}
    asked = failed(
        "c01", lambda a: a.update(clarifications=[{"ref": "new_1", "question": "Which?"}])
    )
    assert asked == {"questions"}


def test_output_that_breaks_the_contract_is_not_valid():
    assert "valid" in failed("c01", lambda a: a["items"][0].pop("title"))
    assert "valid" in failed("c01", lambda a: a["items"][0].update(due="next Friday"))


def test_refs_and_order_do_not_matter_but_wording_is_not_scored():
    def renumber_and_reverse(a):
        for item in a["items"]:
            for key in ("ref", "parent_ref"):
                if key in item:
                    item[key] = item[key].replace("new_", "new_9")
        a["items"].reverse()

    assert failed("c06", renumber_and_reverse) == set()
    assert failed("c01", lambda a: a["items"][0].update(title="Get a crib")) == set()
