"""Builds the GBNF grammar for one request.

The grammar forces the raw JSON form described in codec.py: fixed key order (ref, action,
type, source_span, parent, then the rest), one shape per action, and only the labels this
request offers. A label that was not offered cannot be written, so a date, an ID or a repeat
rule can never be invented. GBNF is llama.cpp's grammar format (see llama.cpp's
grammars/README.md); the same grammar text works on the phone.
"""

from core.types import GTD_BUCKETS, INTENTS, REPEAT_FROM
from modules.placer.labels import INBOX_LABEL, Labels

RAW = "(raw)"  # in _object: a rule that writes its own keys
MAX_ITEMS = 10  # the longest dev case has 4; a runaway list stops here
NEW_TYPES = ("domain", "project", "stream", "task", "subtask")
SPLIT_GRAMMAR = r"""root ::= "{\"parts\": [" part (", " part)* "]}"
part ::= "\"" chr+ "\""
chr ::= [^"\\\x7F\x00-\x1F] | "\\" ["\\/nt]
"""


def build_grammar(labels: Labels, contexts: list[str]) -> str:
    """The grammar for one request, as GBNF text."""
    rules = {
        "root": _seq(
            '"{\\"intent\\": "',
            "intent",
            '", \\"count\\": "',
            "counted",
            '", \\"clarifications\\": "',
            "questions",
            '", \\"new_people\\": "',
            "people",
            '"}"',
        ),
        "intent": _alts(INTENTS),
        # The model says how many items it will write, then writes exactly that many. Without
        # this, small models keep listing candidates as new items until the token limit.
        "counted": " | ".join(
            ['"0, \\"items\\": []"']
            + [
                f'"{n}, \\"items\\": [" item' + ' ", " item' * (n - 1) + ' "]"'
                for n in range(1, MAX_ITEMS + 1)
            ]
        ),  # fmt: skip
        "item": " | ".join(
            ["create", "link", "duplicate", "complete", "reschedule", "handover", "addnote"]
        ),  # fmt: skip
        "create": _object(
            ("ref", "ref"),
            ("action", '"\\"create\\""'),
            (RAW, "typeplace"),
            ("title", "title"),
            ("outcome", "outcome", True),
            ("bucket", "bucket", True),
            ("suggested", "bool"),
            *_optional_fields(labels, contexts),
        ),
        "link": _object(
            ("ref", "ref"),
            ("action", '"\\"link_existing\\""'),
            ("source_span", "spanornull"),
            ("parent", "parent"),
            ("existing", "node"),
            ("suggested", "bool"),
        ),
        "duplicate": _object(
            ("ref", "ref"),
            ("action", '"\\"duplicate_of\\""'),
            ("source_span", "span"),
            ("existing", "node"),
        ),
        "complete": _object(
            ("ref", "ref"),
            ("action", '"\\"complete\\""'),
            ("source_span", "span"),
            ("target", "node"),
        ),
        "reschedule": _object(
            ("ref", "ref"),
            ("action", '"\\"reschedule\\""'),
            ("source_span", "span"),
            ("target", "node"),
            *_time_fields(labels),
        ),
        "handover": _object(
            ("ref", "ref"),
            ("action", '"\\"hand_over\\""'),
            ("source_span", "span"),
            ("target", "node"),
            ("waiting_on", "person"),
            *([("follow_up_at", "date", True)] if labels.dates else []),
        ),
        "addnote": _object(
            ("ref", "ref"),
            ("action", '"\\"add_note\\""'),
            ("source_span", "span"),
            ("target", "node"),
            ("notes", "notes"),
        ),
        "questions": '"[" (question (", " question)*)? "]"',
        "question": _seq('"{\\"about\\": "', "refornull", '", \\"question\\": "', "ask", '"}"'),
        "people": '"[" (newperson (", " newperson)*)? "]"',
        "newperson": _seq('"{\\"ref\\": "', "personref", '", \\"name\\": "', "name", '"}"'),
        "ref": '"\\"new_" [1-9] [0-9]? "\\""',
        "refornull": 'ref | "null"',
        "personref": '"\\"person_" [1-9] "\\""',
        "typeplace": _type_and_place(labels),
        "bucket": _alts(GTD_BUCKETS),
        "bool": '"true" | "false"',
        "parent": " | ".join(["ref", '"null"', _alts(labels.parent_labels())]),
        "node": _alts(labels.item_labels()) if labels.item_labels() else _alts([INBOX_LABEL]),
        "person": " | ".join(
            ["personref", *([_alts(list(labels.people))] if labels.people else [])]
        ),  # fmt: skip
        "blocker": " | ".join(
            ["ref", *([_alts(labels.item_labels())] if labels.item_labels() else [])]
        ),  # fmt: skip
        "span": _string(),
        "spanornull": 'span | "null"',
        "title": _string(),
        "outcome": _string(),
        "notes": _string(),
        "ask": _string(),
        "name": _string(),
        "chr": r'[^"\\\x7F\x00-\x1F] | "\\" ["\\/nt]',
        "repeatfrom": _alts(REPEAT_FROM),
    }
    if labels.dates:
        rules["date"] = _alts(list(labels.dates))
    if labels.repeats:
        rules["repeat"] = _alts(list(labels.repeats))
    if contexts:
        rules["context"] = _alts(sorted(set(contexts)))
    return "\n".join(f"{name} ::= {body}" for name, body in rules.items()) + "\n"


def _type_and_place(labels: Labels) -> str:
    """Type, quote and parent of a new node. The parent must suit the type (core/tree_rules.py):
    a task under a project, stream or INBOX, a subtask under a task, and so on. A parent created
    in the same answer (new_N) is always allowed; the validator checks its type."""
    alternatives = []
    for node_type in NEW_TYPES:
        parents = ['"null"'] if node_type == "domain" else ["ref"]
        if node_type != "domain" and labels.parent_labels_for(node_type):
            parents.append(_alts(labels.parent_labels_for(node_type)))
        alternatives.append(
            f'", \\"type\\": \\"{node_type}\\", \\"source_span\\": " spanornull '
            f'", \\"parent\\": " ({" | ".join(parents)})'
        )
    return " | ".join(f"({a})" for a in alternatives)


def _optional_fields(labels: Labels, contexts: list[str]) -> list[tuple]:
    fields: list[tuple] = []
    if contexts:
        fields.append(("context", "context", True))
    fields += _time_fields(labels)
    if labels.repeats:
        fields += [("repeat", "repeat", True), ("repeat_from", "repeatfrom", True)]
    fields += [("waiting_on", "person", True), ("blocked_by", "blocker", True)]
    if labels.item_labels():
        fields.append(("blocks", "node", True))
    fields.append(("notes", "notes", True))
    return fields


def _time_fields(labels: Labels) -> list[tuple]:
    if not labels.dates:
        return []
    names = ("due", "remind_at", "starts_at", "follow_up_at", "defer_until")
    return [(name, "date", True) for name in names]


def _object(*fields: tuple) -> str:
    """A JSON object with keys in this order. A field is (key, rule) or (key, rule, optional)."""
    parts = ['"{"']
    for n, field in enumerate(fields):
        key, rule = field[0], field[1]
        if key == RAW:  # a rule that writes its own keys, each starting with ", "
            parts.append(rule)
            continue
        optional = len(field) > 2 and field[2]
        sep = "" if n == 0 else ", "
        piece = f'"{sep}\\"{key}\\": " {rule}'
        parts.append(f"({piece})?" if optional else piece)
    parts.append('"}"')
    return " ".join(parts)


def _seq(*parts: str) -> str:
    return " ".join(parts)


def _alts(values) -> str:
    return " | ".join(f'"\\"{v}\\""' for v in values)


def _string() -> str:
    """A JSON string. The length is not bounded in the grammar: a bounded repeat expands into
    one rule per character and makes llama.cpp's sampling very slow. max_tokens bounds it."""
    return '"\\"" chr+ "\\""'
