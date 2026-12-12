"""Shared types. Every module talks to the others only through these.

Each dataclass mirrors one JSON Schema in contracts/. The schemas are the source of truth:
core/tests/test_types_match_contracts.py fails when a dataclass and its schema drift apart,
and the Dart classes are checked against the same schemas.

Dates are local ISO strings exactly as in the contract ("2026-12-14" or "2026-12-14T09:00").
They are kept as text so that Python and Dart store and compare the same thing.
"""

from dataclasses import MISSING, dataclass, field, fields, is_dataclass
from types import NoneType, UnionType
from typing import Any, Union, get_args, get_origin, get_type_hints

NODE_TYPES = ("domain", "project", "stream", "task", "subtask", "inbox")
STATUSES = ("open", "done", "dropped")
GTD_BUCKETS = (
    "next_action",
    "project",
    "waiting_for",
    "calendar",
    "someday_maybe",
    "reference",
    "inbox",
)
REPEAT_FROM = ("due", "completion")
INTENTS = ("capture", "update", "query", "feedback", "unclear")
FILING_ACTIONS = ("create", "link_existing", "duplicate_of")
UPDATE_ACTIONS = ("complete", "reschedule", "hand_over", "add_note")
ACTIONS = FILING_ACTIONS + UPDATE_ACTIONS
TIME_FIELDS = ("due", "remind_at", "starts_at", "follow_up_at", "defer_until")
KNOWN_NAME_KINDS = ("node", "person")
HIT_SOURCES = ("vector", "keyword", "both", "alias", "parent", "fixed")
FLAG_CODES = (
    "needs_confirmation",
    "marked_suggested",
    "date_removed",
    "repeat_removed",
    "link_not_applied",
    "sent_to_inbox",
)

INBOX_ID = "IN"


# --- the tree ---------------------------------------------------------------------------------


@dataclass
class Node:
    id: str
    type: str
    parent_id: str | None
    title: str
    status: str
    path: str
    created_at: str
    updated_at: str
    aliases: list[str] = field(default_factory=list)
    outcome: str | None = None
    notes: str | None = None
    gtd_bucket: str | None = None
    context: str | None = None
    due: str | None = None
    remind_at: str | None = None
    starts_at: str | None = None
    follow_up_at: str | None = None
    defer_until: str | None = None
    waiting_on: str | None = None
    blocked_by: str | None = None
    repeat: str | None = None
    repeat_from: str | None = None
    completed_at: str | None = None


@dataclass
class Person:
    id: str
    name: str
    aliases: list[str] = field(default_factory=list)
    domain_id: str | None = None


@dataclass
class Context:
    name: str
    aliases: list[str] = field(default_factory=list)


# --- what the rules module produces -----------------------------------------------------------


@dataclass
class KnownName:
    id: str
    kind: str
    name: str
    aliases: list[str] = field(default_factory=list)


@dataclass
class DateHint:
    text: str
    value: str
    time_only: bool | None = None


@dataclass
class RepeatHint:
    text: str
    rule: str
    next: str


@dataclass
class NameHint:
    text: str
    id: str


@dataclass
class ContextHint:
    text: str
    context: str


@dataclass
class Hints:
    dates: list[DateHint]
    repeats: list[RepeatHint]
    names: list[NameHint]
    contexts: list[ContextHint]


def no_hints() -> Hints:
    return Hints(dates=[], repeats=[], names=[], contexts=[])


# --- what retrieval produces ------------------------------------------------------------------


@dataclass
class Hit:
    node: Node
    score: float
    source: str


@dataclass
class Candidates:
    nodes: list[Hit]
    people: list[Person]


# --- what the placer produces -----------------------------------------------------------------


@dataclass
class Item:
    ref: str
    action: str
    type: str | None = None
    source_span: str | None = None
    parent_id: str | None = None
    parent_ref: str | None = None
    existing_id: str | None = None
    target_id: str | None = None
    title: str | None = None
    outcome: str | None = None
    notes: str | None = None
    gtd_bucket: str | None = None
    context: str | None = None
    is_suggested: bool | None = None
    due: str | None = None
    remind_at: str | None = None
    starts_at: str | None = None
    follow_up_at: str | None = None
    defer_until: str | None = None
    waiting_on: str | None = None
    waiting_on_ref: str | None = None
    blocked_by: str | None = None
    blocked_by_ref: str | None = None
    blocks: str | None = None
    repeat: str | None = None
    repeat_from: str | None = None


@dataclass
class Clarification:
    question: str
    ref: str | None = None


@dataclass
class NewPerson:
    ref: str
    name: str


@dataclass
class Proposal:
    intent: str
    items: list[Item]
    clarifications: list[Clarification] = field(default_factory=list)
    new_people: list[NewPerson] = field(default_factory=list)


# --- what the validator produces --------------------------------------------------------------


@dataclass
class Flag:
    code: str
    message: str
    ref: str | None = None


@dataclass
class CheckedProposal:
    proposal: Proposal
    flags: list[Flag]


# --- the capture log --------------------------------------------------------------------------


@dataclass
class CaptureRecord:
    id: str
    raw_text: str
    now: str
    tz: str
    rules_hints: Hints
    candidates: Candidates
    created_at: str
    examples_used: list[str] = field(default_factory=list)
    model_output: Proposal | None = None
    answers: dict[str, str] | None = None
    final_output: Proposal | None = None
    embedding: list[float] | None = None
    model_version: str | None = None


# --- JSON in and out --------------------------------------------------------------------------


def to_dict(obj: Any) -> Any:
    """Turn a shared type into plain JSON data.

    A field with no default is always written, even when it is None (a domain's parent_id).
    A field with a default is left out when it is None or an empty list.
    """
    if is_dataclass(obj):
        out = {}
        for f in fields(obj):
            value = getattr(obj, f.name)
            if _is_optional(f) and (value is None or value == []):
                continue
            out[f.name] = to_dict(value)
        return out
    if isinstance(obj, list):
        return [to_dict(v) for v in obj]
    if isinstance(obj, dict):
        return {k: to_dict(v) for k, v in obj.items()}
    return obj


def from_dict[T](cls: type[T], data: dict) -> T:
    """Build a shared type from plain JSON data. Unknown keys are an error, not ignored."""
    names = {f.name for f in fields(cls)}
    unknown = set(data) - names
    if unknown:
        raise ValueError(f"{cls.__name__} has no field {sorted(unknown)}")
    hints = get_type_hints(cls)
    kwargs = {
        name: _convert(hints[name], value)
        for name, value in data.items()
        if value is not None or not _is_optional(_field(cls, name))
    }
    return cls(**kwargs)


def _convert(tp: Any, value: Any) -> Any:
    if value is None:
        return None
    origin = get_origin(tp)
    if origin in (Union, UnionType):
        inner = next(a for a in get_args(tp) if a is not NoneType)
        return _convert(inner, value)
    if origin is list:
        (inner,) = get_args(tp)
        return [_convert(inner, v) for v in value]
    if is_dataclass(tp):
        return from_dict(tp, value)
    return value


def _field(cls: type, name: str):
    return next(f for f in fields(cls) if f.name == name)


def _is_optional(f) -> bool:
    """True when the dataclass field has a default, which is how these types mark 'optional'."""
    return f.default is not MISSING or f.default_factory is not MISSING
