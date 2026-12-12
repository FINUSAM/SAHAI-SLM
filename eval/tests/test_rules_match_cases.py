"""The real rules engine gives exactly the rules_hints written in every dev case."""

import json
from datetime import datetime

import pytest

from core.config import ModuleChoice, stand_ins, with_choices
from core.pipeline import build_engine
from core.text import said
from core.types import to_dict
from eval.cases import load_cases, tree_path

CASES = load_cases("data/dev")
_engines = {}


def _engine(tree: str):
    if tree not in _engines:
        config = with_choices(
            stand_ins(seed_tree=str(tree_path(tree))), rules=ModuleChoice("default")
        )
        _engines[tree] = build_engine(config)
    return _engines[tree]


def _sorted(hints: dict) -> dict:
    return {k: sorted(json.dumps(h, sort_keys=True) for h in hints[k]) for k in hints}


@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_rules_engine_matches_the_case(case: dict):
    engine = _engine(case["tree"])
    got = engine.rules.hints(
        said(case["input"], case.get("answers")),
        engine.known_names(),
        engine.contexts(),
        datetime.fromisoformat(case["now"]),
        case["tz"],
    )
    assert _sorted(to_dict(got)) == _sorted(case["rules_hints"])
