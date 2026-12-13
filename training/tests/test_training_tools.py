"""The M4 tools that need no GPU: outlines, authoring, chat rendering and the data split."""

from pathlib import Path

import pytest

from training import author, tree_outline
from training.chat_render import end_of_turn, render
from training.finetune_lora import held_out, split


def test_an_outline_becomes_a_seed_tree(tmp_path: Path):
    source = tmp_path / "t.txt"
    source.write_text(
        "name: t\ntz: Asia/Kolkata\ndescription: test\npeople:\n  Sam ~ Sammy @Work\n"
        "tree:\nD Work ~ office\n  S Admin\n    T Pay rent ; repeat=FREQ=MONTHLY ; due=2027-01-01\n"
        "    T Get the keys ; waiting=Sam\nINBOX\n  T Call the bank\n"
    )
    seed = tree_outline.convert(source.read_text())
    by_title = {n["title"]: n for n in seed["nodes"]}
    assert by_title["Work"]["aliases"] == ["office"]
    assert by_title["Pay rent"]["repeat"] == "FREQ=MONTHLY"
    assert by_title["Get the keys"]["gtd_bucket"] == "waiting_for"
    assert by_title["Get the keys"]["waiting_on"] == "PE1"
    assert by_title["Call the bank"]["parent_id"] == "IN"


def test_a_written_case_expands_and_is_checked():
    case = {"k": "mark_done", "in": "act broadband bill done", "out": 'done "act broadband bill done" T35'}
    full, problems = author.expand(case, "train_founder", "2027-01-05T09:30:00+05:30", "x-001")
    assert problems == []
    assert full["expected"]["items"][0]["target_id"] == "T35"


def test_a_quote_that_was_not_said_is_a_problem():
    case = {"k": "mark_done", "in": "broadband done", "out": 'done "act broadband bill done" T35'}
    _, problems = author.expand(case, "train_founder", "2027-01-05T09:30:00+05:30", "x-002")
    assert problems


def _template(messages, tokenize=False, add_generation_prompt=False, enable_thinking=True):
    text = "".join(f"<{m['role']}>{m['content']}<eot>\n" for m in messages)
    return text + ("<assistant>" if add_generation_prompt else "")


def test_the_completion_is_the_answer_and_the_end_token():
    end = end_of_turn(_template)
    assert end == "<eot>"
    row = render([{"role": "system", "content": "s"}, {"role": "user", "content": "u"},
                  {"role": "assistant", "content": "a\nend"}], _template, end)  # fmt: skip
    assert row == {"prompt": "<system>s<eot>\n<user>u<eot>\n<assistant>", "completion": "a\nend<eot>"}


def test_render_needs_the_answer_last():
    with pytest.raises(ValueError):
        render([{"role": "user", "content": "u"}], _template, "<eot>")


def test_the_held_out_share_is_stable_and_thinning_keeps_it_apart():
    examples = [{"id": f"c-{i:03d}"} for i in range(400)]
    train, valid = split(examples, 1.0, seed=0)
    assert 20 < len(valid) < 60 and all(held_out(e["id"]) for e in valid)
    quarter, valid_again = split(examples, 0.25, seed=0)
    assert valid_again == valid
    assert len(quarter) == round(len(train) * 0.25)
    assert {e["id"] for e in quarter} <= {e["id"] for e in train}


def test_a_field_from_today_said_in_passing_is_a_problem():
    case = {"k": "appointment", "in": "today was busy, the plumber comes on Monday",
            "out": '+ task "the plumber comes on Monday" S5 "Let the plumber in" start=T1'}  # fmt: skip
    _, problems = author.expand(case, "train_founder", "2027-01-05T09:30:00+05:30", "x-003")
    assert any("today" in p for p in problems)
