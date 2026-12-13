"""Turns the model's raw answer into a proposal, and a proposal back into the raw form.

The raw form is what the model reads and writes: labels instead of IDs, dates and repeat rules,
and short key names. Everything else in the pipeline sees only the contract's proposal.

    raw key       proposal field
    parent        parent_id (C label or INBOX) or parent_ref (new_N)
    existing      existing_id
    target        target_id
    bucket        gtd_bucket
    suggested     is_suggested
    waiting_on    waiting_on (P label) or waiting_on_ref (person_N)
    blocked_by    blocked_by (C label) or blocked_by_ref (new_N)
    due ... defer_until    the date of a T label
    repeat        the rule of an R label; due is set to its next date unless a T label set it
    about         (in a clarification) ref
"""

from core.types import TIME_FIELDS, Clarification, Item, NewPerson, Proposal
from modules.placer.labels import Labels

# Raw item keys in the order the grammar writes them. Every key is optional in this table;
# which ones an action has is decided by the grammar.
RAW_ITEM_KEYS = (
    "ref", "action", "type", "source_span", "parent", "existing", "target", "title", "outcome",
    "bucket", "suggested", "context", *TIME_FIELDS, "repeat", "repeat_from", "waiting_on",
    "blocked_by", "blocks", "notes",
)  # fmt: skip


class DecodeError(ValueError):
    """The raw answer names a label that does not exist, or misses something required."""


def decode(raw: dict, labels: Labels) -> Proposal:
    items = [_decode_item(i, labels) for i in raw.get("items", [])]
    questions = [
        Clarification(question=q["question"], ref=q.get("about") or None)
        for q in raw.get("clarifications", [])
    ]
    people = [NewPerson(ref=p["ref"], name=p["name"]) for p in raw.get("new_people", [])]
    return Proposal(intent=raw["intent"], items=items, clarifications=questions, new_people=people)


def _decode_item(raw: dict, labels: Labels) -> Item:
    item = Item(
        ref=raw["ref"],
        action=raw["action"],
        type=raw.get("type"),
        source_span=raw.get("source_span"),
        title=raw.get("title"),
        outcome=raw.get("outcome"),
        notes=raw.get("notes"),
        gtd_bucket=raw.get("bucket"),
        context=raw.get("context"),
        is_suggested=raw.get("suggested"),
        repeat_from=raw.get("repeat_from"),
    )
    parent = raw.get("parent")
    if parent and parent.startswith("new_"):
        item.parent_ref = parent
    elif parent:
        item.parent_id = _node(parent, labels)
    item.existing_id = _node(raw["existing"], labels) if raw.get("existing") else None
    item.target_id = _node(raw["target"], labels) if raw.get("target") else None
    item.blocks = _node(raw["blocks"], labels) if raw.get("blocks") else None
    blocker = raw.get("blocked_by")
    if blocker and blocker.startswith("new_"):
        item.blocked_by_ref = blocker
    elif blocker:
        item.blocked_by = _node(blocker, labels)
    person = raw.get("waiting_on")
    if person and person.startswith("person_"):
        item.waiting_on_ref = person
    elif person:
        if person not in labels.people:
            raise DecodeError(f"unknown person label {person}")
        item.waiting_on = labels.people[person].id
    for field in TIME_FIELDS:
        if raw.get(field):
            if raw[field] not in labels.dates:
                raise DecodeError(f"unknown date label {raw[field]}")
            setattr(item, field, labels.dates[raw[field]].value)
    if raw.get("repeat"):
        if raw["repeat"] not in labels.repeats:
            raise DecodeError(f"unknown repeat label {raw['repeat']}")
        repeat = labels.repeats[raw["repeat"]]
        item.repeat = repeat.rule
        item.due = item.due or repeat.next  # spec: a repeat sets due to its next occurrence
    if item.action == "create" and item.is_suggested is None:
        item.is_suggested = False
    return item


def _node(label: str, labels: Labels) -> str:
    if label not in labels.nodes:
        raise DecodeError(f"unknown node label {label}")
    return labels.nodes[label].id


def encode(proposal: Proposal, labels: Labels) -> dict:
    """A proposal in the raw form, for a clarification round. Unknown IDs are kept as they are."""
    items = []
    for item in proposal.items:
        raw: dict = {"ref": item.ref, "action": item.action}
        if item.type:
            raw["type"] = item.type
        if item.source_span is not None or item.action == "create":
            raw["source_span"] = item.source_span
        if item.parent_ref or item.parent_id or item.action == "create":
            raw["parent"] = item.parent_ref or _label(item.parent_id, labels)
        for key, value in (("existing", item.existing_id), ("target", item.target_id)):
            if value:
                raw[key] = _label(value, labels)
        for key, value in (("title", item.title), ("outcome", item.outcome),
                           ("bucket", item.gtd_bucket)):  # fmt: skip
            if value:
                raw[key] = value
        if item.is_suggested is not None:
            raw["suggested"] = item.is_suggested
        if item.context:
            raw["context"] = item.context
        for field in TIME_FIELDS:
            value = getattr(item, field)
            if value and not (field == "due" and item.repeat):
                raw[field] = _date_label(value, labels)
        if item.repeat:
            raw["repeat"] = next((k for k, r in labels.repeats.items() if r.rule == item.repeat),
                                 item.repeat)  # fmt: skip
        if item.repeat_from:
            raw["repeat_from"] = item.repeat_from
        if item.waiting_on or item.waiting_on_ref:
            raw["waiting_on"] = item.waiting_on_ref or labels.person_label(item.waiting_on) \
                or item.waiting_on  # fmt: skip
        if item.blocked_by or item.blocked_by_ref:
            raw["blocked_by"] = item.blocked_by_ref or _label(item.blocked_by, labels)
        if item.blocks:
            raw["blocks"] = _label(item.blocks, labels)
        if item.notes:
            raw["notes"] = item.notes
        items.append(raw)
    out: dict = {"intent": proposal.intent, "count": len(items), "items": items}
    out["clarifications"] = [{"about": q.ref, "question": q.question}
                             for q in proposal.clarifications]  # fmt: skip
    out["new_people"] = [{"ref": p.ref, "name": p.name} for p in proposal.new_people]
    return out


def _label(node_id: str | None, labels: Labels) -> str | None:
    if node_id is None:
        return None
    return labels.node_label(node_id) or node_id


def _date_label(value: str, labels: Labels) -> str:
    """The T label whose date gives `value`, also after the 09:00 default was added, and for a
    time said alone ("2 p.m."), after the validator moved it to the target's own day."""
    for label, hint in labels.dates.items():  # an exact match first: "Saturday" and
        if value == hint.value:  # "Saturday at 10 a.m." can both be said
            return label
    for label, hint in labels.dates.items():
        if value.startswith(hint.value + "T"):
            return label
    for label, hint in labels.dates.items():
        if hint.time_only and "T" in value and value.split("T")[1] == hint.value.split("T")[1]:
            return label
    return value
