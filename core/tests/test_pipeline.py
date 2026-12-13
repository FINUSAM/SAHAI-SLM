import json
from dataclasses import replace
from datetime import datetime

import pytest

from core.config import Config, ModuleChoice, load_config, stand_ins
from core.pipeline import AlreadySaved, build_engine
from core.tree_rules import TreeRuleError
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


# --- the review loop (M3) ---


def test_start_logs_the_capture_and_saves_nothing():
    engine = build_engine(config())
    before = to_dict(engine.tree())
    record, checked = engine.start("buy a crib for the baby", NOW, "Asia/Kolkata")
    assert checked.proposal.items[0].parent_id == "P1"
    assert engine.get_capture(record.id).model_output == checked.proposal
    assert record.embedding and record.final_output is None
    assert to_dict(engine.tree()) == before


def test_answer_revises_the_same_capture():
    engine = build_engine(config())
    record, first = engine.start("work on my work", NOW, "Asia/Kolkata")
    assert first.proposal.clarifications
    answers = {"new_1": "the PIH monitoring rollout I need to write the alert rules"}
    again, second = engine.answer(record.id, answers)
    assert again.id == record.id and second.proposal.items[0].parent_id == "P2"
    assert engine.get_capture(record.id).answers == answers


def test_commit_saves_the_kept_version_schedules_it_and_logs_the_correction():
    engine = build_engine(config())
    record, checked = engine.start("remind me at 5 pm to send the invoice to the client", NOW,
                                   "Asia/Kolkata")  # fmt: skip
    final = replace(
        checked.proposal,
        items=[replace(checked.proposal.items[0], title="Send the December invoice")],
    )  # user's fix
    ids = engine.commit(record.id, final, NOW)
    node = engine.get_node(ids["new_1"])
    assert (node.title, node.parent_id, node.remind_at) == (
        "Send the December invoice",
        "S2",
        "2026-12-11T17:00",
    )
    assert engine.scheduled() == [
        (node.id, datetime.fromisoformat("2026-12-11T17:00+05:30"), "remind")
    ]
    logged = engine.get_capture(record.id)
    assert logged.model_output.items[0].title == "Send the invoice to the client"
    assert logged.final_output.items[0].title == "Send the December invoice"
    assert {e["capture_id"] for e in engine.store.edits() if e["source"] == "capture"} == {
        record.id
    }
    with pytest.raises(AlreadySaved):
        engine.commit(record.id, final, NOW)


def test_unticked_items_are_not_saved():
    engine = build_engine(config())
    record, checked = engine.start("buy a crib for the baby", NOW, "Asia/Kolkata")
    before = to_dict(engine.tree())
    assert engine.commit(record.id, replace(checked.proposal, items=[]), NOW) == {}
    assert to_dict(engine.tree()) == before
    assert engine.get_capture(record.id).final_output.items == []


def test_done_on_a_repeating_task_moves_it_to_the_next_date():
    engine = build_engine(config())
    record, checked = engine.start("electricity bill done", NOW, "Asia/Kolkata")
    engine.commit(record.id, checked.proposal, NOW)
    bill = engine.get_node("T12")
    assert (bill.status, bill.due) == ("open", "2027-02-10")  # was due 2027-01-10
    assert ("T12", datetime.fromisoformat("2027-02-10T09:00+05:30"), "due") in engine.scheduled()


def test_a_final_version_that_breaks_the_format_or_a_rule_saves_nothing():
    engine = build_engine(config())
    record, checked = engine.start("buy a crib for the baby", NOW, "Asia/Kolkata")
    before = to_dict(engine.tree())
    broken = replace(checked.proposal, items=[replace(checked.proposal.items[0], type="banana")])
    with pytest.raises(ValueError):
        engine.commit(record.id, broken, NOW)
    under_domain = replace(checked.proposal,
                           items=[replace(checked.proposal.items[0], parent_id="D1")])  # fmt: skip
    with pytest.raises(TreeRuleError):
        engine.commit(record.id, under_domain, NOW)
    assert to_dict(engine.tree()) == before
    assert engine.get_capture(record.id).final_output is None  # still open for review
