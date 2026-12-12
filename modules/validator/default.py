"""The real validator: checks a proposal against the rules in docs/SPEC.md, "Validation rules".

It never asks the model again. What it can repair, it repairs and flags; what it cannot, it
moves to the Inbox or turns into a question. The input proposal is not changed: a corrected copy
is returned with the flags.

Order of work: new people first (items point at them), then each item on its own, then the
links between items (blockers), then the proposal as a whole.
"""

from copy import deepcopy
from datetime import datetime

from core.contracts import schema_errors
from core.fallback import inbox_fallback
from core.text import contains_words
from core.tree_rules import CAN_BE_DONE, node_errors, parent_allowed
from core.types import (
    INBOX_ID,
    TIME_FIELDS,
    UPDATE_ACTIONS,
    Candidates,
    CheckedProposal,
    Clarification,
    Flag,
    Hints,
    Item,
    Node,
    Proposal,
    to_dict,
)
from modules.validator.known import Known
from modules.validator.times import (
    NEEDS_A_TIME,
    accepted_value,
    is_past,
    remind_after_due,
    with_default_time,
)

# Buckets that only the user's wording can choose, so they are left to the model.
WORDING_BUCKETS = ("someday_maybe", "reference")


class DefaultValidator:
    def check(
        self,
        proposal: Proposal,
        text: str,
        hints: Hints,
        candidates: Candidates,
        now: datetime,
        tz: str,
    ) -> CheckedProposal:
        proposal = deepcopy(proposal)
        for item in proposal.items:  # the 09:00 default first: the contract needs a time here
            for field in NEEDS_A_TIME:
                if getattr(item, field):
                    setattr(item, field, with_default_time(field, getattr(item, field)))
        if schema_errors("proposal", to_dict(proposal)):
            return _fallback(text, "The proposal did not match the output format.")
        run = _Run(proposal, text, hints, candidates, now, tz)
        run.check_new_people()
        for item in list(run.proposal.items):
            run.check_item(item)
        run.check_blockers()
        run.finish()
        if schema_errors("proposal", to_dict(run.proposal)):
            return _fallback(text, "The proposal could not be repaired.")
        return CheckedProposal(proposal=run.proposal, flags=run.flags)


def _fallback(text: str, why: str) -> CheckedProposal:
    flag = Flag(code="sent_to_inbox", message=f"{why} The text was put in the Inbox.")
    return CheckedProposal(proposal=inbox_fallback(text), flags=[flag])


class _Run:
    """One validation: the proposal being corrected and the flags raised so far."""

    def __init__(self, proposal, text, hints, candidates, now, tz):
        self.proposal: Proposal = proposal
        self.text: str = text
        self.hints: Hints = hints
        self.now: datetime = now
        self.tz: str = tz
        self.known = Known(candidates, proposal)
        self.flags: list[Flag] = []
        self.updates_removed = False  # an "update" with no items is allowed (phase 2 edits)

    def flag(self, code: str, message: str, ref: str | None = None) -> None:
        self.flags.append(Flag(code=code, message=message, ref=ref))

    # --- people (rules 2 and 4) ---

    def check_new_people(self) -> None:
        for person in list(self.proposal.new_people):
            users = [i for i in self.proposal.items if i.waiting_on_ref == person.ref]
            known = self.known.person_named(person.name)
            if known is not None:  # not new after all: point the items at the known person
                self.proposal.new_people.remove(person)
                for item in users:
                    item.waiting_on_ref, item.waiting_on = None, known.id
                continue
            if not users:  # nothing waits on them, so there is nothing to confirm
                self.proposal.new_people.remove(person)
                continue
            if contains_words(self.text, person.name):
                self.flag("needs_confirmation", f"New person: {person.name}.")
                continue
            self.proposal.new_people.remove(person)
            for item in self.proposal.items:
                if item.waiting_on_ref == person.ref:
                    item.waiting_on_ref = None
                    self.flag("link_not_applied",
                              f"{person.name} was not named in the input.", item.ref)  # fmt: skip

    def check_waiting_on(self, item: Item) -> None:
        if item.waiting_on and item.waiting_on not in self.known.people:
            item.waiting_on = None
            self.flag("link_not_applied", "The person it waits on is not known.", item.ref)
        if item.waiting_on_ref and item.waiting_on_ref not in self.known.new_person_refs():
            item.waiting_on_ref = None
            self.flag("link_not_applied", "The person it waits on is not known.", item.ref)

    # --- one item ---

    def check_item(self, item: Item) -> None:
        if item.action == "create":
            self.check_create(item)
        elif item.action == "link_existing":
            self.check_link(item)
        elif item.action == "duplicate_of":
            self.check_duplicate(item)
        elif item.action in UPDATE_ACTIONS:
            self.check_update(item)

    def check_create(self, item: Item) -> None:
        if not self.parent_resolves(item) or self.breaks_placement(item):
            self.to_inbox(item, "Its place in the tree was not valid.")
        self.fix_fields(item)
        self.check_repeat(item)
        if item.type == "domain":
            self.flag("needs_confirmation", f"New domain: {item.title}.", item.ref)
        self.check_quote(item)
        self.check_dates(item, target=None)
        self.check_context(item)
        self.check_waiting_on(item)
        self.set_bucket(item)

    def check_link(self, item: Item) -> None:
        moved = self.known.node(item.existing_id)
        if moved is None or not self.parent_resolves(item):
            self.drop(item, "link_not_applied", "The item to move or its new place is not known.")
            return
        parent_type = self.known.parent_type(item)
        if not parent_allowed(moved.type, parent_type) or (
            item.parent_id and self.known.is_ancestor(moved.id, item.parent_id)
        ):
            self.drop(item, "link_not_applied", f'"{moved.title}" cannot move there.')
            return
        self.check_quote(item)

    def check_duplicate(self, item: Item) -> None:
        if self.known.node(item.existing_id) is None:
            item.action, item.existing_id = "create", None
            item.type, item.title = "task", item.title or item.source_span
            item.is_suggested = False if item.is_suggested is None else item.is_suggested
            self.to_inbox(item, "The item it repeats is not known.")
            return
        self.check_quote(item)

    def check_update(self, item: Item) -> None:
        target = self.known.node(item.target_id)
        if target is None:
            self.ask_instead(item, f'Which item did you mean by "{item.source_span}"?')
            return
        if not contains_words(self.text, item.source_span or ""):
            self.ask_instead(item, f'Did you mean to change "{target.title}"?')
            return
        if item.action == "complete" and target.type not in CAN_BE_DONE:
            question = (
                f'"{target.title}" is ongoing and cannot be marked done. Did you finish a task '
                "in it, or do you want to close the whole area?"
                if target.type == "stream"
                else f'"{target.title}" cannot be marked done. What did you finish?'
            )
            self.ask_instead(item, question)
            return
        self.check_dates(item, target)
        self.check_context(item)
        self.check_waiting_on(item)
        if item.action == "reschedule" and not any(getattr(item, f) for f in TIME_FIELDS):
            self.ask_instead(item, f'When should "{target.title}" move to?')
        elif item.action == "hand_over" and not (item.waiting_on or item.waiting_on_ref):
            self.ask_instead(item, f'Who is "{target.title}" handed over to?')

    # --- placement and fields (rules 2 and 3) ---

    def parent_resolves(self, item: Item) -> bool:
        if item.parent_ref:
            parent = self.known.item(item.parent_ref)
            return parent is not None and parent is not item and parent.action == "create"
        if item.parent_id:
            return self.known.node(item.parent_id) is not None
        return item.type == "domain"

    def breaks_placement(self, item: Item) -> bool:
        parent, grandparent = self.known.parent_type(item), self.known.grandparent_type(item)
        errors = node_errors(_stub(item.type), _stub(parent), _stub(grandparent))
        return any(e.startswith(f"a {item.type} must sit under") for e in errors)

    def to_inbox(self, item: Item, why: str) -> None:
        item.type, item.parent_id, item.parent_ref = "task", INBOX_ID, None
        item.title = item.title or item.source_span
        if item.gtd_bucket in (None, "project"):
            item.gtd_bucket = "inbox"
        self.flag("sent_to_inbox", f"{why} It was put in the Inbox.", item.ref)

    def fix_fields(self, item: Item) -> None:
        """Quiet repairs of fields a node of this type cannot have."""
        if item.type != "project":
            item.outcome = None
        if item.type in ("domain", "stream"):
            item.gtd_bucket = None
            if item.due:
                item.due = None
                self.flag("date_removed", "A stream has no due date.", item.ref)
        elif item.type == "project":
            item.gtd_bucket = "project"
        elif item.gtd_bucket == "project":
            item.gtd_bucket = "next_action"

    def set_bucket(self, item: Item) -> None:
        """A task's bucket follows from its other fields (decision rules, section 10), so the
        model's choice is replaced. Only "someday" and "reference" wording is the model's call."""
        if item.type not in ("task", "subtask"):
            return
        if item.waiting_on or item.waiting_on_ref:
            bucket = "waiting_for"
        elif item.starts_at:
            bucket = "calendar"
        elif item.parent_id == INBOX_ID:
            bucket = "inbox"
        else:
            bucket = "next_action"
        if bucket in ("next_action", "inbox") and item.gtd_bucket in WORDING_BUCKETS:
            bucket = item.gtd_bucket
        item.gtd_bucket = bucket

    def check_repeat(self, item: Item) -> None:
        if not item.repeat:
            item.repeat_from = None
            return
        hint = next((r for r in self.hints.repeats if r.rule == item.repeat), None)
        in_stream = (
            self.known.parent_type(item) == "stream"
            if item.type == "task"
            else (item.type == "subtask" and self.known.grandparent_type(item) == "stream")
        )
        if hint and in_stream:
            return
        if hint and item.due == hint.next and hint.next not in {d.value for d in self.hints.dates}:
            item.due = None  # the due date only came with the repeat
        item.repeat = item.repeat_from = None
        why = "only a task inside a stream can repeat" if hint else "it was not said"
        self.flag("repeat_removed", f"The repeat was removed: {why}.", item.ref)

    # --- the user's words (rule 5) ---

    def check_quote(self, item: Item) -> None:
        stated = item.action == "duplicate_of" or item.is_suggested is False
        if stated and not contains_words(self.text, item.source_span or ""):
            item.is_suggested = True
            self.flag("marked_suggested", "Its words are not in the input.", item.ref)

    # --- dates and contexts (rules 6, 7 and 8) ---

    def check_dates(self, item: Item, target: Node | None) -> None:
        for field in TIME_FIELDS:
            value = getattr(item, field)
            if not value:
                continue
            final = accepted_value(field, value, self.hints, item.action, target)
            if final is None:
                self.remove_date(item, field, "it was not said")
            elif is_past(final, self.now, self.tz):
                self.remove_date(item, field, "it is in the past")
            else:
                setattr(item, field, final)
        if remind_after_due(item):
            self.remove_date(item, "remind_at", "it is after the due date")

    def remove_date(self, item: Item, field: str, why: str) -> None:
        setattr(item, field, None)
        self.flag("date_removed", f"The {field.replace('_', ' ')} was removed: {why}.", item.ref)

    def check_context(self, item: Item) -> None:
        if item.context and item.context not in {c.context for c in self.hints.contexts}:
            item.context = None  # hints win for contexts; no flag, nothing the user said is lost

    # --- links between tasks (rules 2 and 7) ---

    def check_blockers(self) -> None:
        blocked_by: dict[str, set[str]] = {}  # node or ref -> what it waits for
        for node in self.known.nodes.values():
            if node.blocked_by:
                blocked_by.setdefault(node.id, set()).add(node.blocked_by)

        def reaches(start: str, goal: str) -> bool:
            todo, seen = [start], set()
            while todo:
                key = todo.pop()
                if key == goal:
                    return True
                if key not in seen:
                    seen.add(key)
                    todo.extend(blocked_by.get(key, ()))
            return False

        def add(waiting: str, first: str, item: Item, field: str) -> None:
            if reaches(first, waiting):
                setattr(item, field, None)
                self.flag("link_not_applied", "The link would make a loop.", item.ref)
            else:
                blocked_by.setdefault(waiting, set()).add(first)

        for item in self.proposal.items:
            if item.blocked_by and self.known.node(item.blocked_by) is None:
                item.blocked_by = None
                self.flag("link_not_applied", "The task it waits for is not known.", item.ref)
            if item.blocked_by_ref and self.known.item(item.blocked_by_ref) in (None, item):
                item.blocked_by_ref = None
                self.flag("link_not_applied", "The task it waits for is not known.", item.ref)
            if item.blocks:
                held = self.known.node(item.blocks)
                if held is None or held.blocked_by:
                    item.blocks = None
                    why = "is not known" if held is None else "already waits for something else"
                    self.flag("link_not_applied", f"The task it holds up {why}.", item.ref)
            first = item.blocked_by or item.blocked_by_ref
            if first:
                add(item.ref, first, item, "blocked_by" if item.blocked_by else "blocked_by_ref")
            if item.blocks:
                add(item.blocks, item.ref, item, "blocks")

    # --- removing items, and the proposal as a whole ---

    def drop(self, item: Item, code: str, message: str) -> None:
        self.proposal.items.remove(item)
        self.flag(code, message, item.ref)

    def ask_instead(self, item: Item, question: str) -> None:
        """An update that cannot be applied safely becomes a question. Never a guess."""
        self.proposal.items.remove(item)
        self.proposal.clarifications.append(Clarification(question=question))
        self.updates_removed = True

    def finish(self) -> None:
        refs = {i.ref for i in self.proposal.items}
        for question in self.proposal.clarifications:
            if question.ref and question.ref not in refs:
                question.ref = None
        has_update = any(i.action in UPDATE_ACTIONS for i in self.proposal.items)
        if self.proposal.intent == "update" and self.updates_removed and not has_update:
            self.proposal.intent = "capture" if self.proposal.items else "unclear"
        if (
            self.proposal.intent == "capture"
            and not self.proposal.items
            and not self.proposal.clarifications
        ):
            fallback = inbox_fallback(self.text)
            self.proposal.items = fallback.items
            self.flag("sent_to_inbox", "Nothing usable was proposed. The text went to the Inbox.")


def _stub(node_type: str | None) -> Node | None:
    """A node with only a type, to ask core/tree_rules.py about structure."""
    if node_type is None:
        return None
    return Node(id="", type=node_type, parent_id=None, title="", status="open", path="",
                created_at="", updated_at="")  # fmt: skip
