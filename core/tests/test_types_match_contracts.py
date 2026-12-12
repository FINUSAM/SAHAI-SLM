"""The dataclasses in core/types.py must say the same thing as the JSON Schemas in contracts/.

The schemas are the source of truth and the Dart classes will be checked against them too.
If this test fails, a field was added, removed or renamed on one side only.
"""

import json
from dataclasses import MISSING, fields
from pathlib import Path

import pytest

from core import types as t
from core.contracts import schema_errors, schemas

S = schemas()

# dataclass -> the schema (or part of one) it mirrors
PAIRS = [
    (t.Node, S["node"]),
    (t.Person, S["person"]),
    (t.Context, S["context"]),
    (t.KnownName, S["known_name"]),
    (t.Hints, S["hints"]),
    (t.DateHint, S["hints"]["$defs"]["date_hint"]),
    (t.RepeatHint, S["hints"]["$defs"]["repeat_hint"]),
    (t.NameHint, S["hints"]["$defs"]["name_hint"]),
    (t.ContextHint, S["hints"]["$defs"]["context_hint"]),
    (t.Candidates, S["candidates"]),
    (t.Hit, S["candidates"]["$defs"]["hit"]),
    (t.Proposal, S["proposal"]),
    (t.Item, S["proposal"]["$defs"]["item"]),
    (t.Clarification, S["proposal"]["properties"]["clarifications"]["items"]),
    (t.NewPerson, S["proposal"]["properties"]["new_people"]["items"]),
    (t.CheckedProposal, S["checked_proposal"]),
    (t.Flag, S["checked_proposal"]["properties"]["flags"]["items"]),
    (t.CaptureRecord, S["capture_record"]),
]


@pytest.mark.parametrize("cls, schema", PAIRS, ids=lambda p: getattr(p, "__name__", ""))
def test_same_fields(cls, schema):
    assert {f.name for f in fields(cls)} == set(schema["properties"])


@pytest.mark.parametrize("cls, schema", PAIRS, ids=lambda p: getattr(p, "__name__", ""))
def test_same_required_fields(cls, schema):
    """A field with no default in Python is a required field in the schema."""
    no_default = {
        f.name for f in fields(cls) if f.default is MISSING and f.default_factory is MISSING
    }
    assert no_default == set(schema.get("required", []))


def test_same_allowed_values():
    node, item = S["node"]["properties"], S["proposal"]["$defs"]["item"]["properties"]
    assert list(t.NODE_TYPES) == node["type"]["enum"]
    assert list(t.STATUSES) == node["status"]["enum"]
    assert list(t.GTD_BUCKETS) == node["gtd_bucket"]["enum"] == item["gtd_bucket"]["enum"]
    assert list(t.REPEAT_FROM) == node["repeat_from"]["enum"] == item["repeat_from"]["enum"]
    assert list(t.ACTIONS) == item["action"]["enum"]
    assert list(t.INTENTS) == S["proposal"]["properties"]["intent"]["enum"]
    assert list(t.KNOWN_NAME_KINDS) == S["known_name"]["properties"]["kind"]["enum"]
    assert list(t.HIT_SOURCES) == S["candidates"]["$defs"]["hit"]["properties"]["source"]["enum"]
    flag = S["checked_proposal"]["properties"]["flags"]["items"]["properties"]
    assert list(t.FLAG_CODES) == flag["code"]["enum"]
    # the item type list is the node type list without the Inbox, which is never created
    assert item["type"]["enum"] == [x for x in t.NODE_TYPES if x != "inbox"]
    assert set(t.TIME_FIELDS) <= set(item) and set(t.TIME_FIELDS) <= set(node)


def _strip_nulls(data):
    if isinstance(data, dict):
        return {k: _strip_nulls(v) for k, v in data.items() if v is not None}
    if isinstance(data, list):
        return [_strip_nulls(v) for v in data]
    return data


def _dev_cases():
    for path in sorted(Path("data/dev").glob("*.jsonl")):
        for line in path.read_text().splitlines():
            yield json.loads(line)


def test_proposals_and_hints_survive_a_round_trip():
    """Every expected proposal in the dev set reads into the types and writes back unchanged."""
    for case in _dev_cases():
        proposal = t.from_dict(t.Proposal, case["expected"])
        assert t.to_dict(proposal) == _strip_nulls(case["expected"]), case["id"]
        hints = t.from_dict(t.Hints, case["rules_hints"])
        assert t.to_dict(hints) == case["rules_hints"], case["id"]


def test_written_types_match_their_schemas():
    node = t.Node(id="D1", type="domain", parent_id=None, title="Personal", status="open",
                  path="Personal", created_at="2026-12-11T04:30:00Z",
                  updated_at="2026-12-11T04:30:00Z")  # fmt: skip
    assert t.to_dict(node)["parent_id"] is None  # written even when empty: it is required
    assert "aliases" not in t.to_dict(node)  # optional and empty: left out
    assert schema_errors("node", t.to_dict(node)) == []

    candidates = t.Candidates(nodes=[t.Hit(node=node, score=1.0, source="fixed")], people=[])
    assert schema_errors("candidates", t.to_dict(candidates)) == []

    checked = t.CheckedProposal(
        proposal=t.Proposal(intent="query", items=[]),
        flags=[t.Flag(code="needs_confirmation", message="New domain", ref="new_1")],
    )
    assert schema_errors("checked_proposal", t.to_dict(checked)) == []

    record = t.CaptureRecord(
        id="CAP1", raw_text="x", now="2026-12-11T10:00:00+05:30", tz="Asia/Kolkata",
        rules_hints=t.no_hints(), candidates=candidates, created_at="2026-12-11T04:30:00Z",
    )  # fmt: skip
    assert schema_errors("capture_record", t.to_dict(record)) == []
    assert t.from_dict(t.CaptureRecord, t.to_dict(record)) == record


def test_unknown_field_is_an_error():
    with pytest.raises(ValueError, match="no field"):
        t.from_dict(t.Item, {"ref": "new_1", "action": "create", "titel": "typo"})
