"""Saving a reviewed proposal and the capture log. Each test runs on both stores."""

import json

import pytest

from core.tree_rules import TreeRuleError
from core.types import Candidates, CaptureRecord, Item, NewPerson, Proposal, from_dict, no_hints
from modules.store.interface import NotFound
from modules.store.memory_store import MemoryStore
from modules.store.sqlite_store import SqliteStore

DEMO = json.load(open("data/seed_trees/demo_tree.json"))


@pytest.fixture(params=["sqlite", "memory"])
def store(request):
    ticks = iter(f"2026-12-12T04:{m:02d}:{s:02d}Z" for m in range(60) for s in range(60))
    clock = lambda: next(ticks)  # noqa: E731
    made = (
        SqliteStore(":memory:", clock=clock)
        if request.param == "sqlite"
        else MemoryStore(clock=clock)
    )
    made.load_seed(DEMO)
    made.log_capture(record("cap1"))  # edit_log rows point at a logged capture
    return made


def record(capture_id: str, **extra) -> CaptureRecord:
    return CaptureRecord(id=capture_id, raw_text="buy a crib", now="2026-12-12T10:00:00+05:30",
                         tz="Asia/Kolkata", rules_hints=no_hints(),
                         candidates=Candidates(nodes=[], people=[]),
                         **{"created_at": "2026-12-12T04:30:00Z", **extra})  # fmt: skip


def task(ref, **fields) -> Item:
    return Item(ref=ref, action="create", type=fields.pop("type", "task"), is_suggested=False,
                source_span="x", title=fields.pop("title", "A task"), **fields)  # fmt: skip


def test_new_items_nest_under_each_other_in_any_order(store):
    ids = store.save([
        task("new_2", type="subtask", parent_ref="new_1", title="Measure the room"),
        task("new_1", parent_id="P1", title="Buy a crib", due="2026-12-20"),
    ], capture_id="cap1")  # fmt: skip
    crib, measure = store.get_node(ids["new_1"]), store.get_node(ids["new_2"])
    assert crib.path == "Personal > Baby preparation > Buy a crib" and crib.due == "2026-12-20"
    assert measure.parent_id == crib.id
    assert {e["capture_id"] for e in store.edits()[-2:]} == {"cap1"}
    assert {e["source"] for e in store.edits()[-2:]} == {"capture"}


def test_a_new_person_is_added_and_waited_on(store):
    ids = store.save([task("new_1", parent_id="P2", title="Get the quote from Meera",
                           waiting_on_ref="person_1", gtd_bucket="waiting_for")],
                     [NewPerson(ref="person_1", name="Meera")])  # fmt: skip
    assert store.get_node(ids["new_1"]).waiting_on == ids["person_1"]
    assert ids["person_1"] == "PE8"  # after PE7 in the seed
    assert [p.name for p in store.people()] == ["Mr X", "Meera"]


def test_updates_change_the_existing_items(store):
    store.save([
        Item(ref="new_1", action="complete", target_id="T88", source_span="bank done"),
        Item(ref="new_2", action="reschedule", target_id="T40", source_span="x",
             remind_at="2026-12-14T10:00"),
        Item(ref="new_3", action="hand_over", target_id="T51", source_span="x",
             waiting_on="PE7", follow_up_at="2026-12-15T09:00"),
        Item(ref="new_4", action="add_note", target_id="T60", source_span="x", notes="80% done"),
        Item(ref="new_5", action="add_note", target_id="T60", source_span="x", notes="nearly"),
    ], capture_id="cap1")  # fmt: skip
    assert store.get_node("T88").status == "done" and store.get_node("T88").completed_at
    assert store.get_node("T40").remind_at == "2026-12-14T10:00"
    handed = store.get_node("T51")
    assert (handed.waiting_on, handed.follow_up_at, handed.gtd_bucket) == (
        "PE7",
        "2026-12-15T09:00",
        "waiting_for",
    )
    assert store.get_node("T60").notes == "80% done\nnearly"
    assert [e["action"] for e in store.edits()[-5:]] == [
        "complete",
        "reschedule",
        "hand_over",
        "add_note",
        "add_note",
    ]


def test_a_repeating_task_moves_to_its_next_date(store):
    store.update_node("T12", {"remind_at": "2027-01-08T09:00"})
    store.save([Item(ref="new_1", action="complete", target_id="T12", source_span="paid")],
               next_due={"new_1": "2027-02-10"})  # fmt: skip
    bill = store.get_node("T12")
    assert (bill.status, bill.due, bill.remind_at) == ("open", "2027-02-10", "2027-02-08T09:00")
    with pytest.raises(TreeRuleError, match="next date"):
        store.save([Item(ref="new_1", action="complete", target_id="T12", source_span="paid")])


def test_links_moves_duplicates_and_blockers(store):
    ids = store.save([
        Item(ref="new_1", action="create", type="project", parent_id="D1", title="Move house",
             outcome="We live in the new flat", is_suggested=False, source_span="x"),
        Item(ref="new_2", action="link_existing", existing_id="T88", parent_ref="new_1",
             is_suggested=False, source_span="x"),
        task("new_3", parent_ref="new_1", title="Pack", blocked_by_ref="new_4"),
        task("new_4", parent_ref="new_1", title="Buy boxes", blocks="T60"),
        Item(ref="new_5", action="duplicate_of", existing_id="T40", source_span="x"),
    ])  # fmt: skip
    assert store.get_node("T88").path == "Personal > Move house > Open new bank account"
    assert store.get_node(ids["new_3"]).blocked_by == ids["new_4"]
    assert store.get_node("T60").blocked_by == ids["new_4"]
    assert ids["new_5"] == "T40"


def test_a_broken_rule_saves_nothing(store):
    before = (store.tree(), len(store.edits()), store.people())
    with pytest.raises(TreeRuleError):
        store.save([task("new_1", parent_id="P1", title="Fine"),
                    task("new_2", parent_id="D1", title="A task under a domain")],
                   [NewPerson(ref="person_1", name="Meera")])  # fmt: skip
    assert (store.tree(), len(store.edits()), store.people()) == before


def test_the_capture_log_keeps_each_capture(store):
    proposal = from_dict(Proposal, {"intent": "capture", "items": []})
    store.log_capture(record("cap1", model_output=proposal, answers={"new_1": "the gate"},
                             embedding=[0.5, -1.0, 0.25]))  # fmt: skip
    store.log_capture(record("cap2", created_at="2026-12-12T05:00:00Z"))
    again = store.get_capture("cap1")
    assert again.answers == {"new_1": "the gate"} and again.model_output == proposal
    assert again.embedding == [0.5, -1.0, 0.25]
    assert [r.id for r in store.captures()] == ["cap2", "cap1"]
    with pytest.raises(NotFound):
        store.get_capture("nope")
