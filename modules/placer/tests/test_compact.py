import json
import re
from datetime import datetime

import pytest

from core.config import ModuleChoice, stand_ins, with_choices
from core.pipeline import build_engine
from core.text import said
from core.types import (
    Candidates,
    DateHint,
    Hit,
    Node,
    Person,
    Proposal,
    RepeatHint,
    from_dict,
)
from eval.cases import load_cases, tree_path
from modules.placer import compact
from modules.placer.codec import decode, encode
from modules.placer.grammar import build_grammar
from modules.placer.labels import Labels, make_labels
from modules.placer.prompt import PROMPT_DIR, examples
from modules.placer.tests.gbnf_regex import matches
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
    assert matches(grammar, 'capture 1\n+ task "x" C1 "X" due=T1\nend')
    assert not matches(grammar, 'capture 1\n+ task "x" C1 "X" due=T1')  # no end line
    assert not matches(grammar, 'capture 0' + '\nask "Why?"' * 4 + '\nend')  # 4 questions
    assert not matches(grammar, 'capture 1\n+ task "x" C9 "X"\nend')  # C9 not offered
    assert not matches(grammar, 'capture 1\n+ task "x" C3 "X"\nend')  # a task under a domain
    assert not matches(grammar, 'capture 2\n+ task "x" C1 "X"\nend')  # two announced, one written
    assert not matches(grammar, 'capture 1\n+ task "x" C1 "X" due=T7\nend')  # T7 not offered
    assert not matches(grammar, 'capture 1\n+ task "x" C1 "X" due=2026-03-09\nend')  # a date


def test_lines_read_as_expected():
    raw = compact.parse(
        "capture 2\n"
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
    raw = compact.parse('update 3\ndone C3 "sent it"\nhand C4 "Faiz has it" to=P1 follow=T1\n'
                        'note C2 "half done" "half done"\nend')  # fmt: skip
    done, hand, note = raw["items"]
    assert done == {"ref": "new_1", "action": "complete", "target": "C3", "source_span": "sent it"}
    assert hand["waiting_on"] == "P1" and hand["follow_up_at"] == "T1"
    assert note["notes"] == "half done"


def test_a_wrong_count_is_an_error():
    with pytest.raises(compact.CompactError):
        compact.parse('capture 2\ndone C3 "sent it"\nend')
    with pytest.raises(compact.CompactError):
        compact.parse('capture 1\ndone C3 "sent it"')  # cut off before the end line


def test_the_grammar_parses_in_llama_cpp():
    llama_cpp = pytest.importorskip("llama_cpp")
    llama_cpp.LlamaGrammar.from_string(compact.build_grammar(LABELS, ["calls"]), verbose=False)
    llama_cpp.LlamaGrammar.from_string(compact.build_grammar(make_labels(
        Candidates(nodes=[], people=[]), HINTS, "x"), []), verbose=False)  # fmt: skip


_ENGINES: dict = {}


def _case_labels(case: dict) -> tuple[Labels, list[str]]:
    """Labels offering the whole tree, the people and the dates the rules module finds."""
    if case["tree"] not in _ENGINES:
        config = with_choices(stand_ins(seed_tree=str(tree_path(case["tree"]))),
                              rules=ModuleChoice("default"))  # fmt: skip
        _ENGINES[case["tree"]] = build_engine(config)
    engine = _ENGINES[case["tree"]]
    text = said(case["input"], case.get("answers"))
    hints = engine.rules.hints(text, engine.known_names(), engine.contexts(),
                               datetime.fromisoformat(case["now"]), case["tz"])  # fmt: skip
    candidates = Candidates(nodes=[Hit(node=n, score=1, source="fixed") for n in engine.tree()],
                            people=engine.people())  # fmt: skip
    return make_labels(candidates, hints, seed=text), [c.context for c in hints.contexts]


@pytest.mark.parametrize("case", load_cases("data/dev"), ids=lambda c: c["id"])
def test_every_expected_answer_can_be_written_compactly(case):
    """Each expected proposal, in the raw form, goes to compact text that the request's grammar
    accepts, and reads back as the same raw form (the bucket aside: the validator sets it).
    Compared in the raw form because the validator adds to dates (09:00, a time's own day)."""
    labels, contexts = _case_labels(case)
    raw = encode(from_dict(Proposal, case["expected"]), labels)
    text = compact.render(raw)
    assert matches(compact.build_grammar(labels, contexts), text), text
    back = compact.parse(text)
    assert _without_set_fields(back) == _without_set_fields(raw)
    decode(back, labels)  # every label is known
