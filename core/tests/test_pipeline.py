import json
from datetime import datetime

import pytest

from core.config import Config, ModuleChoice, load_config, stand_ins
from core.pipeline import build_engine
from core.types import to_dict

NOW = datetime.fromisoformat("2026-12-11T10:00:00+05:30")


def config(**changes) -> Config:
    cfg = stand_ins(seed_tree="data/seed_trees/demo_tree.json", cases="data/dev")
    cfg.modules.update(changes)
    return cfg


def test_config_yaml_builds_a_working_engine(tmp_path):
    cfg = load_config("config.yaml")
    assert cfg.modules["placer"].use == "mock"
    cfg.db_path = str(tmp_path / "test.db")
    engine = build_engine(cfg)
    assert engine.get_node("T88").path == "Personal > Money admin > Open new bank account"


def test_capture_runs_every_step_and_saves_nothing():
    engine = build_engine(config())
    before = to_dict(engine.tree())
    result = engine.capture("buy a crib for the baby", NOW, "Asia/Kolkata")
    item = result.checked.proposal.items[0]
    assert (item.action, item.parent_id, item.title) == ("create", "P1", "Buy a crib")
    assert result.checked.flags == []
    assert "P1" in [hit.node.id for hit in result.candidates.nodes]
    assert to_dict(engine.tree()) == before  # nothing is saved without the user's approval


def test_hints_come_from_the_rules_module():
    engine = build_engine(config())
    result = engine.capture(
        "remind me at 5 pm to send the invoice to the client", NOW, "Asia/Kolkata"
    )
    assert [d.value for d in result.hints.dates] == ["2026-12-11T17:00"]


def test_text_the_mock_does_not_know_goes_to_the_inbox_whole():
    engine = build_engine(config())
    proposal = engine.capture(
        "something nobody wrote a case for", NOW, "Asia/Kolkata"
    ).checked.proposal
    assert len(proposal.items) == 1
    assert proposal.items[0].parent_id == "IN"
    assert proposal.items[0].source_span == "something nobody wrote a case for"


def test_fixed_candidates_replace_retrieval():
    engine = build_engine(config())
    result = engine.capture(
        "buy a crib for the baby", NOW, "Asia/Kolkata", candidate_ids=["P1", "IN", "PE7"]
    )
    assert [hit.node.id for hit in result.candidates.nodes] == ["P1", "IN"]
    assert [p.id for p in result.candidates.people] == ["PE7"]
    with pytest.raises(KeyError):
        engine.capture("x", NOW, "Asia/Kolkata", candidate_ids=["NOPE"])


def test_a_clarification_answer_gives_a_revised_proposal():
    engine = build_engine(config())
    first = engine.capture("work on my work", NOW, "Asia/Kolkata").checked.proposal
    assert first.items[0].parent_id == "IN" and len(first.clarifications) == 1
    answers = {"new_1": "the PIH monitoring rollout I need to write the alert rules"}
    second = engine.capture("work on my work", NOW, "Asia/Kolkata", previous=first, answers=answers)
    assert second.checked.proposal.items[0].parent_id == "P2"
    assert second.checked.proposal.clarifications == []
    assert [n.id for n in second.hints.names] == ["D2"]  # "PIH" was said in the answer


def test_known_names_cover_titles_people_and_aliases():
    names = {n.id: n for n in build_engine(config()).known_names()}
    assert names["D4"].aliases == ["hike", "haiku"]
    assert names["PE7"].kind == "person"
    assert "IN" not in names


def test_an_implementation_that_does_not_exist_yet_is_a_clear_error():
    with pytest.raises(ValueError, match="placer: magic"):
        build_engine(config(placer=ModuleChoice("magic")))


def test_config_yaml_uses_the_real_rules_and_validator():
    cfg = load_config("config.yaml")
    assert (cfg.modules["rules"].use, cfg.modules["validator"].use) == ("default", "default")


def test_two_passes_retrieve_once_per_part():
    engine = build_engine(config(placer=ModuleChoice("mock", {"cases": "data/dev", "passes": 2})))
    asked = []

    class Splitting:
        def __init__(self, inner):
            self.inner = inner

        def split(self, text):
            return ["buy a crib", "pay the electricity bill"]

        def propose(self, *args, **kwargs):
            return self.inner.propose(*args, **kwargs)

    class Counting:
        def __init__(self, inner):
            self.inner = inner

        def candidates(self, text, hints, now):
            asked.append(text)
            return self.inner.candidates(text, hints, now)

    engine.placer, engine.retriever = Splitting(engine.placer), Counting(engine.retriever)
    assert engine.passes == 2
    engine.capture("buy a crib and pay the electricity bill", NOW, "Asia/Kolkata")
    assert asked == ["buy a crib and pay the electricity bill", "buy a crib",
                     "pay the electricity bill"]  # fmt: skip


def test_a_new_database_gets_the_seed_tree_once(tmp_path):
    cfg = config(store=ModuleChoice("sqlite"))
    cfg.db_path = str(tmp_path / "sahai.db")
    first = build_engine(cfg)
    first.add_node({"type": "task", "parent_id": "S1", "title": "Pay the water bill"})
    again = build_engine(cfg)  # same file: the seed must not be loaded a second time
    titles = [n.title for n in again.tree()]
    assert titles.count("Money admin") == 1 and "Pay the water bill" in titles
    seed = json.load(open("data/seed_trees/demo_tree.json"))
    assert len(again.tree()) == len(seed["nodes"]) + 1
