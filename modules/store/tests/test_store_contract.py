"""What every store must do. Each test runs against the SQLite store and the in-memory store."""

import json

import pytest

from core.tree_rules import TreeRuleError
from modules.store.interface import NotFound
from modules.store.memory_store import MemoryStore
from modules.store.sqlite_store import SqliteStore

DEMO = json.load(open("data/seed_trees/demo_tree.json"))


@pytest.fixture(params=["sqlite", "memory"])
def store(request):
    ticks = iter(f"2026-12-11T04:{m:02d}:{s:02d}Z" for m in range(60) for s in range(60))
    clock = lambda: next(ticks)  # noqa: E731  a clock that moves one second per call
    made = (
        SqliteStore(":memory:", clock=clock)
        if request.param == "sqlite"
        else MemoryStore(clock=clock)
    )
    made.load_seed(DEMO)
    return made


def paths(store) -> dict[str, str]:
    return {n.id: n.path for n in store.tree()}


# --- loading and reading ---


def test_seed_tree_loads_with_correct_paths(store):
    assert store.tz() == "Asia/Kolkata"
    assert len(store.tree()) == len(DEMO["nodes"])
    p = paths(store)
    assert p["D1"] == "Personal"
    assert p["S1"] == "Personal > Money admin"
    assert p["T88"] == "Personal > Money admin > Open new bank account"
    assert p["T60"] == "HYQE > Phase 1 testing > Test login flow"
    assert p["IN"] == "Inbox"


def test_tree_lists_each_parent_before_its_children(store):
    seen = set()
    for node in store.tree():
        assert node.parent_id is None or node.parent_id in seen
        seen.add(node.id)
    ids = [n.id for n in store.tree()]
    assert ids[ids.index("S1") + 1 : ids.index("S1") + 3] == [
        "T88",
        "T12",
    ]  # a subtree stays together


def test_seed_keeps_optional_fields(store):
    bill = store.get_node("T12")
    assert (bill.repeat, bill.due) == ("FREQ=MONTHLY;BYMONTHDAY=10", "2027-01-10")
    assert store.get_node("D4").aliases == ["hike", "haiku"]
    assert store.get_node("T52").waiting_on == "PE7"


def test_a_seed_goes_only_into_an_empty_store(store):
    with pytest.raises(TreeRuleError, match="empty store"):
        store.load_seed(DEMO)


def test_people_and_contexts(store):
    assert [p.name for p in store.people()] == ["Mr X"]
    assert [p.id for p in store.find_people("mr x")] == ["PE7"]
    assert store.find_people("Mr Y") == []
    assert [c.name for c in store.contexts()] == ["calls", "computer", "errands", "home", "office"]


def test_missing_node(store):
    with pytest.raises(NotFound):
        store.get_node("T999")
    with pytest.raises(NotFound):
        store.update_node("T999", {"title": "x"})


# --- adding ---


def test_add_node_gets_an_id_a_path_and_timestamps(store):
    node = store.add_node({"type": "task", "parent_id": "P1", "title": " Buy a crib "})
    assert node.id == "T89"  # one after the highest task number in the seed
    assert node.title == "Buy a crib"
    assert node.path == "Personal > Baby preparation > Buy a crib"
    assert node.status == "open" and node.created_at == node.updated_at
    assert store.get_node("T89") == node
    assert (
        store.add_node({"type": "subtask", "parent_id": "T89", "title": "Measure the room"}).id
        == "ST1"
    )
    assert store.add_node({"type": "domain", "title": "Mosque committee"}).parent_id is None


@pytest.mark.parametrize(
    "fields",
    [
        {"type": "task", "parent_id": "D1", "title": "A task directly under a domain"},
        {"type": "subtask", "parent_id": "P1", "title": "A subtask under a project"},
        {"type": "project", "parent_id": "P1", "title": "A project inside a project"},
        {"type": "subtask", "parent_id": "IN", "title": "A subtask in the Inbox"},
        {"type": "domain", "parent_id": "D1", "title": "A domain inside a domain"},
        {"type": "task", "title": "A task with no parent"},
        {"type": "inbox", "title": "A second Inbox"},
        {"type": "task", "parent_id": "P1", "title": ""},
        {"type": "task", "parent_id": "NOPE", "title": "Parent does not exist"},
        {
            "type": "stream",
            "parent_id": "D1",
            "title": "A stream with a due date",
            "due": "2027-01-01",
        },
        {"type": "stream", "parent_id": "D1", "title": "A stream with an outcome", "outcome": "x"},
        {"type": "task", "parent_id": "P1", "title": "Repeat in a project", "repeat": "FREQ=DAILY"},
        {"type": "task", "parent_id": "P1", "title": "Bad date", "due": "next Friday"},
        {"type": "task", "parent_id": "P1", "title": "Bad status", "status": "finished"},
        {"type": "task", "parent_id": "P1", "title": "Unknown person", "waiting_on": "PE99"},
        {"type": "task", "parent_id": "P1", "title": "Unknown context", "context": "garden"},
        {"type": "task", "parent_id": "P1", "title": "Unknown blocker", "blocked_by": "T999"},
        {"type": "task", "parent_id": "P1", "title": "Own id", "id": "T1"},
    ],
    ids=lambda f: f["title"] or "empty title",
)
def test_add_node_refuses_what_breaks_a_rule(store, fields):
    before = paths(store)
    with pytest.raises(TreeRuleError):
        store.add_node(fields)
    assert paths(store) == before


def test_a_task_may_sit_in_a_stream_in_a_project_or_in_the_inbox(store):
    for parent in ("S1", "P1", "IN"):
        assert (
            store.add_node({"type": "task", "parent_id": parent, "title": "x"}).parent_id == parent
        )
    repeating = store.add_node(
        {"type": "task", "parent_id": "S1", "title": "Pay rent", "repeat": "FREQ=MONTHLY",
         "repeat_from": "due", "due": "2027-01-01", "context": "computer"}
    )  # fmt: skip
    assert repeating.repeat == "FREQ=MONTHLY"


# --- changing ---


def test_rename_rebuilds_the_paths_below(store):
    store.update_node("D1", {"title": "Life"})
    p = paths(store)
    assert p["D1"] == "Life"
    assert p["T88"] == "Life > Money admin > Open new bank account"
    assert p["T40"] == "Life > Baby preparation > Book hospital checkup"
    assert p["T60"] == "HYQE > Phase 1 testing > Test login flow"  # other domains untouched


def test_move_rebuilds_the_paths_below(store):
    sub = store.add_node({"type": "subtask", "parent_id": "T88", "title": "Collect ID proof"})
    store.update_node("T88", {"parent_id": "P1"})
    assert store.get_node("T88").path == "Personal > Baby preparation > Open new bank account"
    assert store.get_node(sub.id).path == (
        "Personal > Baby preparation > Open new bank account > Collect ID proof"
    )


def test_move_must_keep_the_type_rules(store):
    with pytest.raises(TreeRuleError):
        store.update_node("T88", {"parent_id": "D1"})  # a task under a domain
    with pytest.raises(TreeRuleError):
        store.update_node("P1", {"parent_id": "P2"})  # a project under a project
    with pytest.raises(TreeRuleError, match="under itself"):
        store.update_node("T88", {"parent_id": "T88"})
    assert store.get_node("T88").parent_id == "S1"


def test_a_repeating_task_cannot_leave_its_stream(store):
    with pytest.raises(TreeRuleError, match="repeat"):
        store.update_node("T12", {"parent_id": "P1"})
    # nor can a task whose subtask repeats
    rent = store.add_node({"type": "task", "parent_id": "S1", "title": "Rent"})
    store.add_node({"type": "subtask", "parent_id": rent.id, "title": "Send receipt",
                    "repeat": "FREQ=MONTHLY"})  # fmt: skip
    with pytest.raises(TreeRuleError, match="repeat"):
        store.update_node(rent.id, {"parent_id": "P1"})
    assert store.get_node(rent.id).parent_id == "S1"


def test_update_fields_and_clear_them(store):
    node = store.update_node("T40", {"due": "2026-12-20", "notes": "Ask for a morning slot",
                                     "aliases": ["checkup"], "context": "calls"})  # fmt: skip
    assert (node.due, node.notes, node.aliases, node.context) == (
        "2026-12-20", "Ask for a morning slot", ["checkup"], "calls")  # fmt: skip
    assert node.updated_at > node.created_at
    cleared = store.update_node("T40", {"due": None, "aliases": None})
    assert cleared.due is None and cleared.aliases == []
    with pytest.raises(TreeRuleError, match="cannot be set"):
        store.update_node("T40", {"type": "project"})
    with pytest.raises(TreeRuleError, match="cannot be set"):
        store.update_node("T40", {"path": "Somewhere else"})


def test_done_and_reopened(store):
    done = store.update_node("T40", {"status": "done"})
    assert done.status == "done" and done.completed_at == done.updated_at
    assert store.update_node("T40", {"status": "open"}).completed_at is None
    assert store.update_node("P1", {"status": "done"}).status == "done"  # a project can be done


def test_what_cannot_be_marked_done(store):
    with pytest.raises(TreeRuleError, match="stream cannot be marked done"):
        store.update_node("S1", {"status": "done"})
    with pytest.raises(TreeRuleError, match="domain cannot be marked done"):
        store.update_node("D1", {"status": "done"})
    with pytest.raises(TreeRuleError, match="repeating"):
        store.update_node("T12", {"status": "done"})  # needs the rules module, M2


def test_blocked_by_links_form_no_loop(store):
    store.update_node("T40", {"blocked_by": "T88"})
    store.update_node("T51", {"blocked_by": "T40"})
    with pytest.raises(TreeRuleError, match="loop"):
        store.update_node("T88", {"blocked_by": "T51"})
    with pytest.raises(TreeRuleError, match="loop"):
        store.update_node("T60", {"blocked_by": "T60"})


def test_the_inbox_is_fixed(store):
    for change in ({"title": "Later"}, {"status": "dropped"}, {"parent_id": "D1"}):
        with pytest.raises(TreeRuleError, match="Inbox"):
            store.update_node("IN", change)
    with pytest.raises(TreeRuleError, match="Inbox"):
        store.drop_node("IN")
    with pytest.raises(TreeRuleError, match="Inbox"):
        store.delete_node("IN")


# --- dropping and deleting ---


def test_drop_sets_a_status_and_removes_nothing(store):
    count = len(store.tree())
    dropped = store.drop_node("P1")
    assert dropped.status == "dropped"
    assert len(store.tree()) == count
    assert store.get_node("T40").status == "open"  # descendants keep their own status


def test_delete_removes_a_leaf_only(store):
    with pytest.raises(TreeRuleError, match="no children"):
        store.delete_node("P1")
    store.delete_node("T40")
    with pytest.raises(NotFound):
        store.get_node("T40")
    store.delete_node("P1")  # now it has no children


def test_delete_clears_links_that_pointed_at_the_node(store):
    store.update_node("T40", {"blocked_by": "T88"})
    store.delete_node("T88")
    assert store.get_node("T40").blocked_by is None


def test_a_deleted_id_is_not_handed_out_again(store):
    first = store.add_node({"type": "task", "parent_id": "P1", "title": "one"})
    store.delete_node(first.id)
    second = store.add_node({"type": "task", "parent_id": "P1", "title": "two"})
    assert first.id == "T89" and second.id == "T90"


# --- the edit log ---


def test_every_change_is_logged_with_before_and_after(store):
    assert store.edits() == []  # loading a seed is not an edit
    node = store.add_node({"type": "task", "parent_id": "P1", "title": "Buy a crib"})
    store.update_node(node.id, {"title": "Buy a cot"})
    store.drop_node(node.id)
    store.delete_node(node.id)
    log = store.edits()
    assert [(e["action"], e["source"]) for e in log] == [
        ("create", "manual"), ("update", "manual"), ("drop", "manual"), ("delete", "manual")]  # fmt: skip
    assert log[0]["before"] is None and log[0]["after"]["title"] == "Buy a crib"
    assert (log[1]["before"]["title"], log[1]["after"]["title"]) == ("Buy a crib", "Buy a cot")
    assert log[2]["after"]["status"] == "dropped"
    assert log[3]["after"] is None and log[3]["before"]["id"] == node.id


def test_a_refused_change_is_not_logged(store):
    with pytest.raises(TreeRuleError):
        store.update_node("S1", {"status": "done"})
    assert store.edits() == []
