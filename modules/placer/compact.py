"""The compact answer format: one short line per item instead of JSON.

The model writes far fewer tokens this way, and on a phone the answer, not the prompt, is the
slow part (docs/m2_results.md). The lines carry exactly what the JSON raw form carries; `parse`
turns them into that raw form, so codec.decode, the validator and the output contract are the
same for both formats. `render` goes the other way, for the worked examples and for the previous
proposal in a clarification round.

    + task "pay the gas bill" C5 "Pay the gas bill" due=T1
    ? task - #1 "Book the flights"             ? = suggested; - = no quote
    + link "the paint" C9 #1                   move existing C9 under new item 1
    same "renew the car insurance" C7          duplicate_of
    done "sent the quote" C3                   complete
    move "move the fix to Tuesday" C1 start=T2 reschedule
    hand "Faiz will do the printer" C4 to=P1 follow=T1
    note "the install is 80% done" "80% done" C2
    person @1 "Meera"                          a new person, after the items
    ask #3 "What is the thing to sort out?"    a question; "ask" alone for the whole message
    end                                        always the last line

Neither the intent nor the number of items is written first. The intent is update if any line
is done, move, hand or note, and capture otherwise; when there are no items, the only line
before end is one word: query, feedback, unclear, or update (a request to move, rename or drop
something). In M2 a first line such as "capture 3" made the model commit before it had read
its own lines: it wrote "capture" and then a correct done line, which the intent threw away,
or "3" for a one-item message and then padded the answer to three items.

Item lines are numbered by position: the first is #1 (ref new_1). A create line is
marker, type, quote, parent, title, then optional words in a fixed order:
outcome= someday|reference context= due= remind= start= follow= defer= repeat= from= wait=
blocked_by= blocks= notes=. The bucket is not written: the validator sets it from these fields.

The request lists each candidate as a label then its quoted path, and in M2 a label followed by
a quote made the model copy that path or title. So in an update line no quote follows the
label, a quote is a run of the user's words, and a title cannot hold ">". A new item keeps the
parent before the title: written after the title, the parent followed the title's wording and
ignored the names the rules found ("karma counter" -> C14).
"""

import re

from core.types import REPEAT_FROM
from modules.placer.labels import INBOX_LABEL, Labels

MAX_ITEMS = 10
MAX_EXTRA = 3  # new people, and questions, at most this many each
END = "end"  # the last line: without it the model kept adding questions until the token limit
NEW_TYPES = ("domain", "project", "stream", "task", "subtask")
NO_ITEM_INTENTS = ("query", "feedback", "unclear", "update")  # the line when no items
EXTRA_LINES = ("person ", "ask ")  # the lines after the items
UPDATE_ACTIONS = ("complete", "reschedule", "hand_over", "add_note")
QUOTE_STRIP = ".,!?;:()[]{}'\u2018\u2019\u201c\u201d"  # around a word, not part of the quote

# raw key -> word in a line, in the order the grammar writes them
DATE_WORDS = {"due": "due", "remind_at": "remind", "starts_at": "start",
              "follow_up_at": "follow", "defer_until": "defer"}  # fmt: skip
WORDING_BUCKETS = {"someday_maybe": "someday", "reference": "reference"}

_TOKEN = re.compile(r'(\w+)="([^"]*)"|(\w+)=(\S+)|"([^"]*)"|(\S+)')


class CompactError(ValueError):
    """The text is not in the compact format."""


# --- text -> raw form ----------------------------------------------------------------------


def parse(text: str) -> dict:
    """The raw form (as codec.decode reads it) of an answer in the compact format."""
    lines = [line.strip() for line in text.strip().splitlines() if line.strip()]
    if not lines or lines[-1] != END:
        raise CompactError("the answer did not end with the end line (cut off?)")
    lines = lines[:-1]
    if not lines:
        raise CompactError("empty answer")
    if lines[0] in NO_ITEM_INTENTS:
        intent, item_lines, rest = lines[0], [], lines[1:]
    else:
        count = next((n for n, line in enumerate(lines) if line.startswith(EXTRA_LINES)),
                     len(lines))  # fmt: skip
        intent, item_lines, rest = None, lines[:count], lines[count:]
        if not 1 <= count <= MAX_ITEMS:
            raise CompactError(f"{count} item lines; 1 to {MAX_ITEMS} allowed")
    count = len(item_lines)
    raw: dict = {"intent": intent, "count": count, "items": [], "clarifications": [],
                 "new_people": []}  # fmt: skip
    for n, line in enumerate(item_lines, start=1):
        raw["items"].append(_parse_item(line, f"new_{n}"))
    if intent is None:
        raw["intent"] = intent_of(raw["items"])
    for line in rest:
        tokens = _tokens(line)
        if tokens[0] == ("word", "person") and len(tokens) == 3:
            raw["new_people"].append({"ref": _ref(tokens[1][1]), "name": tokens[2][1]})
        elif tokens[0] == ("word", "ask") and len(tokens) in (2, 3):
            about = _ref(tokens[1][1]) if len(tokens) == 3 else None
            raw["clarifications"].append({"about": about, "question": tokens[-1][1]})
        else:
            raise CompactError(f"unknown line: {line!r}")
    return raw


def intent_of(items: list[dict]) -> str:
    """The intent that a list of one or more items implies."""
    return "update" if any(i["action"] in UPDATE_ACTIONS for i in items) else "capture"


def _parse_item(line: str, ref: str) -> dict:
    tokens = _tokens(line)
    words = [value for _, value in tokens]
    head = words[0]
    item: dict = {"ref": ref}
    if head in ("+", "?"):
        item["suggested"] = head == "?"
        if words[1] == "link":
            item.update(action="link_existing", source_span=_span(tokens[2]),
                        existing=words[3], parent=_ref(words[4]))  # fmt: skip
            return item
        item.update(action="create", type=words[1], source_span=_span(tokens[2]),
                    parent=_ref(words[3]), title=words[4])  # fmt: skip
        _parse_fields(tokens[5:], item)
        if item["type"] in ("task", "subtask"):
            item.setdefault("bucket", "next_action")  # the validator sets the real one
        return item
    actions = {"same": "duplicate_of", "done": "complete", "move": "reschedule",
               "hand": "hand_over", "note": "add_note"}  # fmt: skip
    if head not in actions or len(words) < 3:
        raise CompactError(f"unknown item line: {line!r}")
    item["action"] = actions[head]
    item["source_span"] = words[1]
    if head == "note":  # note "quote" "progress" C2
        if len(words) != 4:
            raise CompactError(f"bad note line: {line!r}")
        item["notes"], item["target"] = words[2], words[3]
        return item
    item["existing" if head == "same" else "target"] = words[2]
    _parse_fields(tokens[3:], item)
    return item


def _parse_fields(tokens: list[tuple[str, str]], item: dict) -> None:
    keys = {word: key for key, word in DATE_WORDS.items()}
    keys.update({"outcome": "outcome", "context": "context", "repeat": "repeat",
                 "from": "repeat_from", "wait": "waiting_on", "to": "waiting_on",
                 "blocked_by": "blocked_by", "blocks": "blocks", "notes": "notes"})  # fmt: skip
    flags = {word: bucket for bucket, word in WORDING_BUCKETS.items()}
    for kind, value in tokens:
        if kind == "word" and value in flags:
            item["bucket"] = flags[value]
        elif kind.startswith("field:") and kind[6:] in keys:
            key = keys[kind[6:]]
            item[key] = _ref(value) if key in ("waiting_on", "blocked_by") else value
        else:
            raise CompactError(f"unknown field {value!r}")


def _tokens(line: str) -> list[tuple[str, str]]:
    """("field:key", value), ("quoted", text) or ("word", text), in order."""
    out = []
    for m in _TOKEN.finditer(line):
        if m.group(1):
            out.append((f"field:{m.group(1)}", m.group(2)))
        elif m.group(3):
            out.append((f"field:{m.group(3)}", m.group(4)))
        elif m.group(5) is not None:
            out.append(("quoted", m.group(5)))
        else:
            out.append(("word", m.group(6)))
    return out


def _span(token: tuple[str, str]) -> str | None:
    return None if token == ("word", "-") else token[1]


def _ref(word: str) -> str | None:
    if word == "-":
        return None
    if word.startswith("#"):
        return f"new_{word[1:]}"
    if word.startswith("@"):
        return f"person_{word[1:]}"
    return word


# --- raw form -> text ----------------------------------------------------------------------


def render(raw: dict) -> str:
    """An answer in the raw form (codec.encode, examples.jsonl) as compact text."""
    items = raw["items"]
    if items and raw["intent"] != intent_of(items):
        raise CompactError(f"intent {raw['intent']!r} does not follow from the items")
    if not items and raw["intent"] not in NO_ITEM_INTENTS:
        raise CompactError(f"intent {raw['intent']!r} needs at least one item")
    lines = [_render_item(item) for item in items] if items else [raw["intent"]]
    lines += [f'person {_short(p["ref"])} "{p["name"]}"' for p in raw.get("new_people", [])]
    for q in raw.get("clarifications", []):
        about = f"{_short(q['about'])} " if q.get("about") else ""
        lines.append(f'ask {about}"{q["question"]}"')
    return "\n".join([*lines, END])


def _render_item(item: dict) -> str:
    action = item["action"]
    span = f'"{item["source_span"]}"' if item.get("source_span") else "-"
    if action in ("create", "link_existing"):
        mark = "?" if item.get("suggested") else "+"
        if action == "link_existing":
            return f"{mark} link {span} {item['existing']} {_short(item.get('parent'))}"
        line = f'{mark} {item["type"]} {span} {_short(item.get("parent"))} "{item["title"]}"'
        return line + _render_fields(item)
    word = {"duplicate_of": "same", "complete": "done", "reschedule": "move",
            "hand_over": "hand", "add_note": "note"}[action]  # fmt: skip
    target = item.get("existing") if action == "duplicate_of" else item.get("target")
    if action == "add_note":
        return f'note {span} "{item.get("notes") or ""}" {target}'
    line = f"{word} {span} {target}"
    if action == "hand_over":
        line += f" to={_short(item['waiting_on'])}"
        item = {k: v for k, v in item.items() if k != "waiting_on"}
    return line + _render_fields(item)


def _render_fields(item: dict) -> str:
    out = ""
    if item.get("outcome"):
        out += f' outcome="{item["outcome"]}"'
    if item.get("bucket") in WORDING_BUCKETS:
        out += f" {WORDING_BUCKETS[item['bucket']]}"
    if item.get("context"):
        out += f" context={item['context']}"
    for key, word in DATE_WORDS.items():
        if item.get(key):
            out += f" {word}={item[key]}"
    if item.get("repeat"):
        out += f" repeat={item['repeat']}"
    if item.get("repeat_from"):
        out += f" from={item['repeat_from']}"
    for key, word in (("waiting_on", "wait"), ("blocked_by", "blocked_by"), ("blocks", "blocks")):
        if item.get(key):
            out += f" {word}={_short(item[key])}"
    if item.get("notes"):
        out += f' notes="{item["notes"]}"'
    return out


def _short(ref: str | None) -> str:
    if not ref:
        return "-"
    if ref.startswith("new_"):
        return "#" + ref[4:]
    if ref.startswith("person_"):
        return "@" + ref[7:]
    return ref


# --- grammar -------------------------------------------------------------------------------


def build_grammar(labels: Labels, contexts: list[str], said: str = "") -> str:
    """The GBNF grammar for one request in the compact format: the same limits as the JSON
    grammar (only offered labels, parents that suit the type, at most 10 items).

    With `said` (everything the user said), a quote can only be a run of the user's words. In
    M2 the model often quoted the candidate's title instead ("Pay electricity bill" for
    "electricity bill done"), and the validator rightly turns such an update into a question.
    """
    nodes = labels.item_labels() or [INBOX_LABEL]
    people = list(labels.people)
    rules = {
        "root": "("
        + " | ".join([f'"{w}"' for w in NO_ITEM_INTENTS] + ["items"])
        + ")"
        + " newperson?" * MAX_EXTRA
        + " ask?" * MAX_EXTRA
        + ' "\\nend"',
        # A move needs a new date, so there is no move line when the message has none.
        # one to MAX_ITEMS item lines: item ("\n" item ("\n" item ...)?)?
        "items": "item" + ' ("\\n" item' * (MAX_ITEMS - 1) + ")?" * (MAX_ITEMS - 1),
        "item": "create | link | same | done | "
        + ("move | " if labels.dates else "")
        + "hand | note",
        "create": '("+ " | "? ") typeplace flag? fields',  # typeplace: type to parent, outcome
        "link": '("+ " | "? ") "link " span " " node " " (ref | '
        + _alts(labels.parent_labels())
        + ")",
        "same": '"same " quote " " node',
        "done": '"done " quote " " node',
        "hand": '"hand " quote " " node " to=" person'
        + (' (" follow=" date)?' if labels.dates else ""),
        "note": '"note " quote " " str " " node',
        "typeplace": _type_and_place(labels),
        "flag": '" someday" | " reference"',
        "fields": " ".join(
            ([f'(" context=" ({_alts(sorted(set(contexts)))}))?'] if contexts else [])
            + ["dates"]
            + (
                ['(" repeat=" repeat (" from=" (' + _alts(REPEAT_FROM) + "))?)?"]
                if labels.repeats
                else []
            )
            + [
                '(" wait=" person)?',
                '(" blocked_by=" (ref | node))?',
                '(" blocks=" node)?',
                '(" notes=" str)?',
            ]
        ),  # fmt: skip
        "dates": " ".join(f'(" {w}=" date)?' for w in DATE_WORDS.values())
        if labels.dates
        else '""',
        "node": _alts(nodes),
        "person": "personref" + (" | " + _alts(people) if people else ""),
        "ref": '"#" [1-9]',
        "personref": '"@" [1-9]',
        "span": 'quote | "-"',
        "str": '"\\"" chr+ "\\""',
        # A title cannot hold ">", so the model cannot copy a candidate's path as a title.
        "title": '"\\"" [^"\\\\>\\x7F\\x00-\\x1F]+ "\\""',
        "chr": r'[^"\\\x7F\x00-\x1F]',
        "newperson": '"\\nperson " personref " " str',
        "ask": '"\\nask " (ref " ")? str',
    }
    rules.update(_quote_rules(said))
    if labels.dates:
        rules["move"] = '"move " quote " " node newdates'
        rules["newdates"] = _at_least_one([f'" {w}=" date' for w in DATE_WORDS.values()])
        rules["date"] = _alts(list(labels.dates))
    if labels.repeats:
        rules["repeat"] = _alts(list(labels.repeats))
    return "\n".join(f"{name} ::= {body}" for name, body in rules.items()) + "\n"


def quote_words(said: str) -> list[list[str]]:
    """The user's words as a quote may use them, split on spaces: each as written, and without
    the punctuation around it ("p.m." or "p.m"). Double quotes and backslashes are left out."""
    out = []
    for token in said.split():
        word = token.replace('"', "").replace("\\", "")
        if not word.strip(QUOTE_STRIP) or not word.isprintable():
            continue
        out.append(list(dict.fromkeys([word, word.strip(QUOTE_STRIP)])))
    return out


def _quote_rules(said: str) -> dict[str, str]:
    """quote ::= a run of one or more of the user's words, in their order, in double quotes.

    Rule w3 is "word 3, then optionally a space and the run from word 4", so the grammar grows
    with the length of the message, not with the number of possible runs.
    """
    words = quote_words(said)
    if not words:
        return {"quote": "str"}
    rules = {"quote": '"\\"" (' + " | ".join(f"w{i}" for i in range(len(words))) + ') "\\""'}
    for i, word in enumerate(words):
        rest = f' (" " w{i + 1})?' if i + 1 < len(words) else ""
        rules[f"w{i}"] = "(" + " | ".join(f'"{w}"' for w in word) + ")" + rest
    return rules


def _type_and_place(labels: Labels) -> str:
    """Type, quote, a parent that suits the type, title; a project then states its outcome."""
    alternatives = []
    for node_type in NEW_TYPES:
        parents = ['"-"'] if node_type == "domain" else ["ref"]
        if node_type != "domain" and labels.parent_labels_for(node_type):
            parents.append(_alts(labels.parent_labels_for(node_type)))
        outcome = ' " outcome=" str' if node_type == "project" else ""
        alternatives.append(f'"{node_type} " span " " ({" | ".join(parents)}) " " title{outcome}')
    return " | ".join(f"({a})" for a in alternatives)


def _at_least_one(pieces: list[str]) -> str:
    """The pieces in order, each optional, but at least one of them."""
    return " | ".join(
        "(" + " ".join([pieces[i]] + [f"({p})?" for p in pieces[i + 1 :]]) + ")"
        for i in range(len(pieces))
    )


def _alts(values, suffix: str = "") -> str:
    return " | ".join(f'"{v}{suffix}"' for v in values)
