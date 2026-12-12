"""Every expected answer in the dev cases can be written in the compact format: render gives
text that the request's grammar accepts, and parse reads it back as the same raw answer.
Here, not in modules/placer/tests, because it needs the pipeline and the cases."""

from datetime import datetime

import pytest

from core.config import ModuleChoice, stand_ins, with_choices
from core.pipeline import build_engine
from core.text import said
from core.types import Candidates, Hit, Proposal, from_dict
from eval.cases import load_cases, tree_path
from modules.placer import compact
from modules.placer.codec import decode, encode
from modules.placer.labels import Labels, make_labels
from modules.placer.tests.gbnf_match import matches
from modules.placer.tests.test_compact import _without_set_fields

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
    accepts (every quote a run of the user's words), and reads back as the same raw form (the bucket aside: the validator sets it).
    Compared in the raw form because the validator adds to dates (09:00, a time's own day)."""
    labels, contexts = _case_labels(case)
    words = said(case["input"], case.get("answers"))
    raw = encode(from_dict(Proposal, case["expected"]), labels)
    text = compact.render(raw)
    assert matches(compact.build_grammar(labels, contexts, words), text), text
    back = compact.parse(text)
    assert _without_set_fields(back) == _without_set_fields(raw)
    decode(back, labels)  # every label is known
