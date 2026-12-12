from datetime import datetime

from core.types import (
    Candidates,
    Clarification,
    ContextHint,
    DateHint,
    Hints,
    Hit,
    Item,
    NewPerson,
    Node,
    Person,
    Proposal,
    RepeatHint,
    no_hints,
)
from modules.validator.default import DefaultValidator

NOW = datetime.fromisoformat("2026-12-11T10:00:00+05:30")
TZ = "Asia/Kolkata"


def node(id, type, parent_id, title, **fields) -> Node:
    return Node(id=id, type=type, parent_id=parent_id, title=title, status="open", path=title,
                created_at="", updated_at="", **fields)  # fmt: skip


TREE = [
    node("D1", "domain", None, "Personal"),
    node("S1", "stream", "D1", "Money admin"),
    node("P1", "project", "D1", "Move house", gtd_bucket="project"),
    node("T1", "task", "P1", "Book the movers", gtd_bucket="next_action", due="2026-12-20"),
    node("T2", "task", "P1", "Pack the books", gtd_bucket="next_action", blocked_by="T1"),
]
CANDIDATES = Candidates(
    nodes=[Hit(node=n, score=1.0, source="fixed") for n in TREE],
    people=[Person(id="PE1", name="Faiz")],
)


def check(items, text, hints=None, intent="capture", **extra):
    proposal = Proposal(intent=intent, items=items, **extra)
    return DefaultValidator().check(proposal, text, hints or no_hints(), CANDIDATES, NOW, TZ)


def task(**fields) -> Item:
    base = dict(ref="new_1", action="create", type="task", parent_id="P1", title="Do it",
                gtd_bucket="next_action", is_suggested=False, source_span="do it")  # fmt: skip
    return Item(**{**base, **fields})


def codes(checked) -> list[str]:
    return [f.code for f in checked.flags]


def test_a_valid_item_passes_with_no_flags():
    checked = check([task()], "do it")
    assert checked.proposal.items == [task()] and checked.flags == []


def test_an_unknown_parent_sends_the_item_to_the_inbox():
    checked = check([task(parent_id="P99")], "do it")
    assert checked.proposal.items[0].parent_id == "IN"
    assert codes(checked) == ["sent_to_inbox"]


def test_a_task_directly_under_a_domain_goes_to_the_inbox():
    checked = check([task(parent_id="D1")], "do it")
    assert checked.proposal.items[0].parent_id == "IN"


def test_words_not_in_the_input_make_the_item_suggested():
    checked = check([task(source_span="buy milk")], "do it")
    assert checked.proposal.items[0].is_suggested is True
    assert codes(checked) == ["marked_suggested"]


def test_quotes_ignore_case_and_punctuation():
    assert check([task(source_span="Do it!")], "well, do   it").flags == []


def test_an_invented_date_is_removed():
    checked = check([task(due="2026-12-24")], "do it")
    assert checked.proposal.items[0].due is None
    assert codes(checked) == ["date_removed"]


def test_a_reminder_said_without_a_time_gets_nine_oclock():
    hints = Hints(dates=[DateHint("Monday", "2026-12-14")], repeats=[], names=[], contexts=[])
    checked = check([task(remind_at="2026-12-14")], "do it Monday", hints)
    assert checked.proposal.items[0].remind_at == "2026-12-14T09:00"


def test_a_past_time_is_removed():
    hints = Hints(dates=[DateHint("9 am", "2026-12-11T09:00", True)], repeats=[], names=[],
                  contexts=[])  # fmt: skip
    checked = check([task(remind_at="2026-12-11T09:00")], "do it at 9 am", hints)
    assert checked.proposal.items[0].remind_at is None


def test_a_reminder_after_the_deadline_is_removed():
    hints = Hints(dates=[DateHint("Monday", "2026-12-14"), DateHint("Tuesday", "2026-12-15")],
                  repeats=[], names=[], contexts=[])  # fmt: skip
    item = task(due="2026-12-14", remind_at="2026-12-15")
    checked = check([item], "do it by Monday, remind me Tuesday", hints)
    assert checked.proposal.items[0].remind_at is None and checked.proposal.items[0].due


def test_a_repeat_outside_a_stream_is_removed_with_its_date():
    hints = Hints(dates=[], repeats=[RepeatHint("every day", "FREQ=DAILY", "2026-12-11")],
                  names=[], contexts=[])  # fmt: skip
    item = task(repeat="FREQ=DAILY", due="2026-12-11", repeat_from="completion")
    checked = check([item], "do it every day", hints)
    kept = checked.proposal.items[0]
    assert (kept.repeat, kept.due, kept.repeat_from) == (None, None, None)
    assert codes(checked) == ["repeat_removed"]


def test_a_repeat_inside_a_stream_is_kept():
    hints = Hints(dates=[], repeats=[RepeatHint("every day", "FREQ=DAILY", "2026-12-11")],
                  names=[], contexts=[])  # fmt: skip
    item = task(parent_id="S1", repeat="FREQ=DAILY", due="2026-12-11")
    assert check([item], "do it every day", hints).flags == []


def test_a_context_not_offered_is_removed_quietly():
    hints = Hints(dates=[], repeats=[], names=[], contexts=[ContextHint("call", "calls")])
    assert check([task(context="calls")], "do it, call", hints).proposal.items[0].context
    checked = check([task(context="errands")], "do it, call", hints)
    assert checked.proposal.items[0].context is None and checked.flags == []


def test_a_new_domain_and_a_new_person_need_confirmation():
    domain = Item(ref="new_1", action="create", type="domain", source_span="health",
                  title="Health", is_suggested=False)  # fmt: skip
    waiting = task(ref="new_2", gtd_bucket="waiting_for", waiting_on_ref="person_1")
    checked = check([domain, waiting], "health, do it, ask Ravi",
                    new_people=[NewPerson(ref="person_1", name="Ravi")])  # fmt: skip
    assert codes(checked) == ["needs_confirmation", "needs_confirmation"]


def test_a_new_person_not_named_in_the_input_is_dropped():
    waiting = task(gtd_bucket="waiting_for", waiting_on_ref="person_1")
    checked = check([waiting], "do it", new_people=[NewPerson(ref="person_1", name="Ravi")])
    assert checked.proposal.new_people == [] and checked.proposal.items[0].waiting_on_ref is None


def test_completing_a_stream_becomes_a_question():
    item = Item(ref="new_1", action="complete", source_span="money admin is done",
                target_id="S1")  # fmt: skip
    checked = check([item], "money admin is done", intent="update")
    assert checked.proposal.intent == "unclear" and checked.proposal.items == []
    assert "ongoing" in checked.proposal.clarifications[0].question


def test_an_update_on_an_unknown_target_becomes_a_question():
    item = Item(ref="new_1", action="complete", source_span="it is done", target_id="T99")
    checked = check([item], "it is done", intent="update")
    assert checked.proposal.items == [] and len(checked.proposal.clarifications) == 1


def test_a_time_alone_in_a_reschedule_keeps_the_targets_day():
    hints = Hints(dates=[DateHint("5 pm", "2026-12-11T17:00", True)], repeats=[], names=[],
                  contexts=[])  # fmt: skip
    item = Item(ref="new_1", action="reschedule", source_span="move the movers to 5 pm",
                target_id="T1", due="2026-12-11T17:00")  # fmt: skip
    checked = check([item], "move the movers to 5 pm", hints, intent="update")
    assert checked.proposal.items[0].due == "2026-12-20T17:00"


def test_a_blocker_loop_is_not_applied():
    # T2 already waits for T1. "T1 waits for T2" would close a loop.
    item = Item(ref="new_1", action="create", type="task", source_span="do it", parent_id="P1",
                title="Do it", gtd_bucket="next_action", is_suggested=False, blocks="T1",
                blocked_by="T2")  # fmt: skip
    checked = check([item], "do it")
    assert "link_not_applied" in codes(checked)
    assert checked.proposal.items[0].blocks is None or checked.proposal.items[0].blocked_by is None


def test_a_second_blocker_is_not_applied():
    checked = check([task(blocks="T2")], "do it")
    assert checked.proposal.items[0].blocks is None and codes(checked) == ["link_not_applied"]


def test_a_link_that_would_make_a_node_its_own_ancestor_is_dropped():
    item = Item(ref="new_1", action="link_existing", source_span="do it", existing_id="P1",
                parent_id="T1", is_suggested=False)  # fmt: skip
    checked = check([item], "do it")
    assert all(i.action != "link_existing" for i in checked.proposal.items)
    assert codes(checked)[0] == "link_not_applied"


def test_an_empty_capture_falls_back_to_the_inbox():
    checked = check([], "something odd")
    assert checked.proposal.items[0].parent_id == "IN"
    assert checked.proposal.items[0].title == "something odd"
    assert codes(checked) == ["sent_to_inbox"]


def test_a_question_alone_is_kept():
    checked = check([], "do it", clarifications=[Clarification(question="Which one?")])
    assert checked.proposal.items == [] and checked.flags == []


def test_the_input_proposal_is_not_changed():
    item = task(due="2026-12-24")
    check([item], "do it")
    assert item.due == "2026-12-24"


def test_a_new_person_nothing_waits_on_is_dropped():
    checked = check([task()], "do it, Ravi", new_people=[NewPerson(ref="person_1", name="Ravi")])
    assert checked.proposal.new_people == [] and checked.flags == []


def test_a_new_person_who_is_already_known_becomes_the_known_person():
    waiting = task(gtd_bucket="waiting_for", waiting_on_ref="person_1")
    checked = check([waiting], "do it, ask Faiz",
                    new_people=[NewPerson(ref="person_1", name="faiz")])  # fmt: skip
    item = checked.proposal.items[0]
    assert (item.waiting_on, item.waiting_on_ref) == ("PE1", None)
    assert checked.proposal.new_people == [] and checked.flags == []




def bucket_of(**fields) -> str | None:
    hints = Hints(dates=[DateHint("Monday at 11", "2026-12-14T11:00", True)], repeats=[],
                  names=[], contexts=[])  # fmt: skip
    return check([task(**fields)], "do it Monday at 11", hints).proposal.items[0].gtd_bucket


def test_the_bucket_follows_from_the_other_fields():
    assert bucket_of(gtd_bucket="calendar") == "next_action"
    assert bucket_of(parent_id="IN", gtd_bucket="calendar") == "inbox"
    assert bucket_of(starts_at="2026-12-14T11:00", gtd_bucket="next_action") == "calendar"
    assert bucket_of(waiting_on="PE1", starts_at="2026-12-14T11:00") == "waiting_for"


def test_someday_wording_is_kept_but_a_time_wins():
    assert bucket_of(gtd_bucket="someday_maybe") == "someday_maybe"
    assert bucket_of(gtd_bucket="reference", starts_at="2026-12-14T11:00") == "calendar"
