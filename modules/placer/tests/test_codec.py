from core.types import (
    Candidates,
    ContextHint,
    DateHint,
    Hints,
    Hit,
    Node,
    Person,
    RepeatHint,
)
from modules.placer.codec import DecodeError, decode, encode
from modules.placer.labels import INBOX_LABEL, make_labels


def node(id, type, title) -> Node:
    return Node(id=id, type=type, parent_id=None, title=title, status="open", path=title,
                created_at="", updated_at="")  # fmt: skip


CANDIDATES = Candidates(
    nodes=[
        Hit(node=node(i, t, n), score=1.0, source="fixed")
        for i, t, n in [
            ("S1", "stream", "Bills"),
            ("T5", "task", "Fix the gate"),
            ("IN", "inbox", "Inbox"),
        ]
    ],  # fmt: skip
    people=[Person(id="PE1", name="Faiz")],
)
HINTS = Hints(
    dates=[DateHint("Monday", "2026-12-14"), DateHint("5 pm", "2026-12-11T17:00", True)],
    repeats=[RepeatHint("every month on the 5th", "FREQ=MONTHLY;BYMONTHDAY=5", "2027-01-05")],
    names=[],
    contexts=[ContextHint("call", "calls")],
)
LABELS = make_labels(CANDIDATES, HINTS, seed="any text")


def label_of(node_id: str) -> str:
    return LABELS.node_label(node_id)


def test_labels_are_shuffled_but_the_same_for_the_same_text():
    again = make_labels(CANDIDATES, HINTS, seed="any text")
    assert {k: n.id for k, n in again.nodes.items()} == {k: n.id for k, n in LABELS.nodes.items()}
    assert LABELS.nodes[INBOX_LABEL].id == "IN"
    assert sorted(k for k in LABELS.nodes if k != INBOX_LABEL) == ["C1", "C2"]


def test_the_inbox_is_offered_even_when_retrieval_left_it_out():
    labels = make_labels(Candidates(nodes=[], people=[]), HINTS, seed="x")
    assert labels.nodes[INBOX_LABEL].id == "IN"


def test_labels_become_ids_dates_and_rules():
    raw = {"intent": "update", "items": [
        {"ref": "new_1", "action": "create", "type": "task", "source_span": "pay rent",
         "parent": label_of("S1"), "title": "Pay rent", "bucket": "next_action",
         "suggested": False, "repeat": "R1", "waiting_on": "P1", "context": "calls"},
        {"ref": "new_2", "action": "reschedule", "source_span": "gate at 5 pm",
         "target": label_of("T5"), "starts_at": "T2"},
        {"ref": "new_3", "action": "create", "type": "subtask", "source_span": "x",
         "parent": "new_1", "title": "X", "suggested": False, "waiting_on": "person_1",
         "blocked_by": "new_2", "remind_at": "T1"},
    ], "clarifications": [{"about": "new_3", "question": "Which?"}],
       "new_people": [{"ref": "person_1", "name": "Ravi"}]}  # fmt: skip
    proposal = decode(raw, LABELS)
    first, second, third = proposal.items
    assert (first.parent_id, first.repeat, first.due) == ("S1", "FREQ=MONTHLY;BYMONTHDAY=5",
                                                          "2027-01-05")  # fmt: skip
    assert (first.waiting_on, first.gtd_bucket, first.is_suggested) == ("PE1", "next_action", False)
    assert (second.target_id, second.starts_at) == ("T5", "2026-12-11T17:00")
    assert (third.parent_ref, third.waiting_on_ref, third.blocked_by_ref) == (
        "new_1", "person_1", "new_2")  # fmt: skip
    assert third.remind_at == "2026-12-14"
    assert proposal.clarifications[0].ref == "new_3"
    assert proposal.new_people[0].name == "Ravi"


def test_an_unknown_label_is_an_error():
    raw = {"intent": "capture", "items": [{"ref": "new_1", "action": "complete",
                                           "source_span": "x", "target": "C9"}]}  # fmt: skip
    try:
        decode(raw, LABELS)
    except DecodeError:
        return
    raise AssertionError("C9 was accepted")


def test_encode_gives_back_the_raw_form():
    raw = {"intent": "capture", "count": 1, "items": [
        {"ref": "new_1", "action": "create", "type": "task", "source_span": "pay rent",
         "parent": label_of("S1"), "title": "Pay rent", "bucket": "next_action",
         "suggested": False, "remind_at": "T1", "repeat": "R1"},
    ], "clarifications": [], "new_people": []}  # fmt: skip
    proposal = decode(raw, LABELS)
    proposal.items[0].remind_at = "2026-12-14T09:00"  # as the validator leaves it
    assert encode(proposal, LABELS) == raw


def test_encode_prefers_the_date_said_with_its_time():
    hints = Hints(dates=[DateHint("Saturday", "2026-12-12"),
                         DateHint("Saturday at 10 a.m.", "2026-12-12T10:00")],
                  repeats=[], names=[], contexts=[])  # fmt: skip
    labels = make_labels(CANDIDATES, hints, seed="any text")
    raw = {"intent": "capture", "count": 1, "items": [
        {"ref": "new_1", "action": "create", "type": "task", "source_span": "pay rent",
         "parent": label_of("S1"), "title": "Pay rent", "bucket": "calendar",
         "suggested": False, "starts_at": "T2"},
    ], "clarifications": [], "new_people": []}  # fmt: skip
    assert encode(decode(raw, labels), labels) == raw
