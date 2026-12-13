"""The development, training and golden sets never share a tree or an input."""

import json
from pathlib import Path

from eval.cases import SEED_TREES_DIR, load_cases

SETS = json.loads(Path("data/sets.json").read_text())
CASE_FOLDERS = {"dev": "data/dev", "train": "data/train/cases", "golden": "data/golden"}


def test_no_tree_is_in_two_sets():
    seen: dict[str, str] = {}
    for name in ("dev", "train", "golden"):
        for tree in SETS[name]:
            assert tree not in seen, f"{tree} is in {seen.get(tree)} and {name}"
            seen[tree] = name


def test_every_seed_tree_is_in_a_set():
    listed = {t for name in ("dev", "train", "golden") for t in SETS[name]}
    on_disk = {p.stem for p in SEED_TREES_DIR.glob("*.json")}
    assert on_disk == listed


def test_cases_use_only_their_own_set_s_trees():
    for name, folder in CASE_FOLDERS.items():
        if Path(folder).is_dir():
            wrong = {c["tree"] for c in load_cases(folder)} - set(SETS[name])
            assert not wrong, f"{folder} uses {sorted(wrong)}"


def test_no_training_input_is_a_development_input():
    def inputs(folder: str) -> set[str]:
        if not Path(folder).is_dir():
            return set()
        return {" ".join(c["input"].lower().split()) for c in load_cases(folder)}

    train = inputs("data/train/cases")
    assert not train & inputs("data/dev")
    assert not train & inputs("data/golden")
