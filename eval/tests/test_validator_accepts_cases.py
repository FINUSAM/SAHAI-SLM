"""Every expected answer in the dev cases passes the real validator unchanged.

The cases are written to the decision rules, so the validator must not repair any of them.
The only flags allowed are the confirmations every new domain and new person needs.
"""

from datetime import datetime

import pytest

from core.config import ModuleChoice, stand_ins, with_choices
from core.pipeline import build_engine
from core.text import said
from core.types import Hints, Proposal, from_dict, to_dict
from eval.cases import load_cases, tree_path

CASES = load_cases("data/dev")
_engines = {}


def _engine(tree: str):
    if tree not in _engines:
        config = stand_ins(seed_tree=str(tree_path(tree)))
        _engines[tree] = build_engine(with_choices(config, validator=ModuleChoice("default")))
    return _engines[tree]


@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_expected_answer_passes_unchanged(case: dict):
    engine = _engine(case["tree"])
    ids = case.get("candidates") or [n.id for n in engine.tree()] + [p.id for p in engine.people()]
    checked = engine.validator.check(
        from_dict(Proposal, case["expected"]),
        said(case["input"], case.get("answers")),
        from_dict(Hints, case["rules_hints"]),
        engine.fixed_candidates(ids),
        datetime.fromisoformat(case["now"]),
        case["tz"],
    )
    assert to_dict(checked.proposal) == to_dict(from_dict(Proposal, case["expected"]))
    new_domains = sum(1 for i in case["expected"]["items"] if i.get("type") == "domain")
    confirmations = new_domains + len(case["expected"].get("new_people", []))
    assert [f.code for f in checked.flags] == ["needs_confirmation"] * confirmations
