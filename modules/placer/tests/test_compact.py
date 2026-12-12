import json
import re

import pytest

from core.types import (
    Candidates,
    DateHint,
    Node,
    Person,
    RepeatHint,
    no_hints,
)
from modules.placer import compact
from modules.placer.grammar import build_grammar
from modules.placer.labels import Labels, make_labels
from modules.placer.prompt import PROMPT_DIR, examples
from modules.placer.tests.gbnf_match import matches
from modules.placer.tests.test_codec import HINTS, LABELS

EXAMPLE_LINES = [json.loads(line) for line in
                 (PROMPT_DIR / "examples.jsonl").read_text().splitlines() if line.strip()]  # fmt: skip


def _without_set_fields(raw: dict) -> dict:
    """A raw answer without what the compact form leaves out: the count key, empty fields, and a
    bucket the validator sets anyway."""
    items = []
    for item in raw["items"]:
        item = {k: v for k, v in item.items() if v is not None}
        if item.get("bucket") not in compact.WORDING_BUCKETS:
            item.pop("bucket", None)
        items.append(item)
    return {**{k: v for k, v in raw.items() if k != "count"}, "items": items}


def _example_labels(request: str) -> Labels:
    """The labels a worked example's request offers, read back from its text."""
    nodes, people, dates, repeats = {}, {}, {}, {}
    for line in request.splitlines():
        if m := re.match(r'(C\d+|INBOX) (\w+) "', line):
            nodes[m.group(1)] = Node(id=m.group(1), type=m.group(2), parent_id=None, title="",
                                     status="open", path="", created_at="", updated_at="")  # fmt: skip
        for label, name in re.findall(r"\b(P\d+) (\w+)", line if line.startswith("People") else ""):
            people[label] = Person(id=label, name=name)
        for label in re.findall(r'\b(T\d+) "', line if line.startswith("Dates") else ""):
            dates[label] = DateHint("x", "2026-03-07")
        for label in re.findall(r'\b(R\d+) "', line if line.startswith("Repeats") else ""):
            repeats[label] = RepeatHint("x", "FREQ=DAILY", "2026-03-07")
    return Labels(nodes=nodes, people=people, dates=dates, repeats=repeats)


def _example_contexts(request: str) -> list[str]:
    return re.findall(r"-> (\w+)", request.split("Contexts:")[1]) if "Contexts:" in request else []


def test_every_worked_example_survives_render_and_parse():
    for example in EXAMPLE_LINES:
        raw = example["answer"]
        assert _without_set_fields(compact.parse(compact.render(raw))) == _without_set_fields(raw)


def test_the_compact_answers_are_much_shorter():
    as_json = sum(len(answer) for _, answer in examples("json"))
    as_lines = sum(len(answer) for _, answer in examples("compact"))
    assert as_lines < 0.5 * as_json


def test_the_grammars_accept_their_worked_examples():
    for example, (_, json_answer), (_, line_answer) in zip(
        EXAMPLE_LINES, examples("json"), examples("compact"), strict=True
    ):
        labels = _example_labels(example["request"])
        contexts = _example_contexts(example["request"])
        assert matches(compact.build_grammar(labels, contexts), line_answer), line_answer
        assert matches(build_grammar(labels, contexts), json_answer), json_answer


def test_the_grammar_refuses_what_was_not_offered():
    labels = _example_labels(EXAMPLE_LINES[0]["request"])  # C1 stream, C3 domain, T1
    grammar = compact.build_grammar(labels, ["calls"])
    assert matches(grammar, '+ task "x" C1 "X" due=T1\nend')
    assert not matches(grammar, '+ task "x" C1 "X" due=T1')  # no end line
    assert not matches(grammar, "unclear" + '\nask "Why?"' * 4 + "\nend")  # 4 questions
    assert not matches(grammar, '+ task "x" C9 "X"\nend')  # C9 not offered
    assert not matches(grammar, '+ task "x" C3 "X"\nend')  # a task under a domain
    assert not matches(grammar, '+ task "x" C1 "X"\n' * 11 + "end")  # more than 10 items
    assert not matches(grammar, '+ task "x" C1 "X" due=T7\nend')  # T7 not offered
    assert not matches(grammar, '+ task "x" C1 "X" due=2026-03-09\nend')  # a date


def test_lines_read_as_expected():
    raw = compact.parse(
        '+ project "plan the trip" C2 "Plan the trip" outcome="The trip is booked."\n'
        '+ task "Meera will send options" #1 "Get the options" follow=T1 wait=@1\n'
        'person @1 "Meera"\n'
        'ask #2 "Which hotel?"\n'
        "end"
    )
    project, task = raw["items"]
    assert project["outcome"] == "The trip is booked." and project["parent"] == "C2"
    assert task["parent"] == "new_1" and task["waiting_on"] == "person_1"
    assert task["follow_up_at"] == "T1" and task["suggested"] is False
    assert raw["new_people"] == [{"ref": "person_1", "name": "Meera"}]
    assert raw["clarifications"] == [{"about": "new_2", "question": "Which hotel?"}]


def test_updates_read_as_expected():
    raw = compact.parse('done "sent it" C3\nhand "Faiz has it" C4 to=P1 follow=T1\n'
                        'note "half done" "half done" C2\nend')  # fmt: skip
    done, hand, note = raw["items"]
    assert done == {"ref": "new_1", "action": "complete", "target": "C3", "source_span": "sent it"}
    assert hand["waiting_on"] == "P1" and hand["follow_up_at"] == "T1"
    assert note["notes"] == "half done"
    assert raw["intent"] == "update"  # it follows from the done, hand and note lines


def test_the_intent_follows_from_the_lines():
    assert compact.parse('+ task "x" C1 "X"\nend')["intent"] == "capture"
    assert compact.parse('+ task "x" C1 "X"\ndone "y" C3\nend')["intent"] == "update"
    assert compact.parse('query\nend') == {"intent": "query", "count": 0, "items": [],
                                            "clarifications": [], "new_people": []}  # fmt: skip
    for bad in ("capture\nend", "0\nend", 'capture 1\n+ task "x" C1 "X"\nend'):
        with pytest.raises(compact.CompactError):
            compact.parse(bad)
    with pytest.raises(compact.CompactError):  # an intent the lines do not support
        compact.render({"intent": "capture", "items": [{"action": "complete", "target": "C3",
                                                        "source_span": "y"}]})  # fmt: skip


def test_a_misplaced_or_missing_line_is_an_error():
    with pytest.raises(compact.CompactError):
        compact.parse(
            'done "sent it" C3\nperson @1 "Meera"\ndone "y" C2\nend'
        )  # item after a person
    with pytest.raises(compact.CompactError):
        compact.parse('done "sent it" C3')  # cut off before the end line


def test_the_grammar_parses_in_llama_cpp():
    llama_cpp = pytest.importorskip("llama_cpp")
    llama_cpp.LlamaGrammar.from_string(compact.build_grammar(LABELS, ["calls"]), verbose=False)
    llama_cpp.LlamaGrammar.from_string(compact.build_grammar(make_labels(
        Candidates(nodes=[], people=[]), HINTS, "x"), []), verbose=False)  # fmt: skip


def test_a_quote_is_a_run_of_the_users_words():
    labels = _example_labels(EXAMPLE_LINES[0]["request"])
    grammar = compact.build_grammar(
        labels, ["calls"], 'Electricity bill done, call "Mr X" at 2 p.m.'
    )
    expected = {
        "Electricity bill done,": True,
        "Electricity bill done": True,
        "Mr X": True,
        "at 2 p.m.": True,
        "p.m": True,
        "electricity bill done": False,
    }  # exact case
    for quote, ok in expected.items():
        assert matches(grammar, f'done "{quote}" C1\nend') == ok, quote
    assert matches(grammar, 'done "Electricity bill done, call Mr X at 2 p.m." C1\nend')
    assert not matches(grammar, 'done "Pay electricity bill" C1\nend')  # a title, not a quote
    assert not matches(grammar, 'done "bill call" C1\nend')  # words skipped
    assert matches(grammar, '+ task "Mr X" C1 "Call Mr X"\nend')  # titles are free
    assert not matches(grammar, '+ task "Mr X" C1 "HYQE > Call Mr X"\nend')  # no path as title


def test_a_move_needs_a_date_and_only_a_project_has_an_outcome():
    labels = _example_labels(EXAMPLE_LINES[0]["request"])  # T1 offered
    grammar = compact.build_grammar(labels, ["calls"])
    assert matches(grammar, 'move "x" C1 start=T1\nend')
    assert not matches(grammar, 'move "x" C1\nend')  # no new date
    assert not matches(grammar, '+ task "x" C1 "X" outcome="Done."\nend')
    no_dates = compact.build_grammar(
        make_labels(Candidates(nodes=[], people=[]), no_hints(), "x"), []
    )
    assert not matches(no_dates, 'move "x" INBOX\nend')
