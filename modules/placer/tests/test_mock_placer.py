from datetime import datetime

from core.contracts import schema_errors
from core.types import Candidates, Proposal, no_hints, to_dict
from modules.placer.mock import MockPlacer

NOTHING = Candidates(nodes=[], people=[])


NOW = datetime.fromisoformat("2026-12-11T10:00:00+05:30")
TZ = "Asia/Kolkata"


def test_replays_the_answer_written_for_a_text():
    answer = Proposal(intent="query", items=[])
    placer = MockPlacer({"what is due on Monday": answer})
    assert placer.propose("what is due on Monday", no_hints(), NOTHING, NOW, TZ) is answer


def test_unknown_text_becomes_one_inbox_item_that_matches_the_contract():
    text = "a long ramble " * 20
    proposal = MockPlacer().propose(text, no_hints(), NOTHING, NOW, TZ)
    assert schema_errors("proposal", to_dict(proposal)) == []
    (item,) = proposal.items
    assert (item.parent_id, item.gtd_bucket, item.is_suggested) == ("IN", "inbox", False)
    assert item.source_span == text and len(item.title) <= 80


def test_dev_cases_are_replayed_and_a_clarification_round_is_kept_apart():
    placer = MockPlacer.from_case_files("data/dev")
    first = placer.propose("work on my work", no_hints(), NOTHING, NOW, TZ)
    answers = {"new_1": "the PIH monitoring rollout I need to write the alert rules"}
    second = placer.propose(
        "work on my work", no_hints(), NOTHING, NOW, TZ, previous=first, answers=answers
    )
    assert first.items[0].parent_id == "IN"
    assert second.items[0].parent_id == "P2"
