from pathlib import Path

import pytest

from core.config import load_config
from eval.cases import load_cases
from eval.retrieval_eval import TARGET, needed_ids, run

MODEL = load_config().modules["embedder"].options.get("model", "")
INSTALLED = (Path("models/embed") / MODEL / "model.onnx").exists()


def test_needed_ids_are_every_stored_id_the_answer_uses():
    case = {
        "expected": {
            "items": [
                {"ref": "new_1", "action": "complete", "target_id": "T1"},
                {"ref": "new_2", "action": "create", "parent_id": "P2", "blocked_by": "T3",
                 "waiting_on": "PE1"},
                {"ref": "new_3", "action": "create", "parent_ref": "new_2"},
                {"ref": "new_4", "action": "duplicate_of", "existing_id": "T9"},
            ]
        }
    }  # fmt: skip
    assert needed_ids(case) == {"T1", "P2", "T3", "PE1", "T9"}


@pytest.mark.skipif(not INSTALLED, reason="the embedding model in config.yaml is not downloaded")
def test_retrieval_meets_the_m1_target_on_the_development_cases():
    rows = run(load_cases("data/dev"), load_config())
    misses = [(r["id"], r["missing"]) for r in rows if not r["passed"]]
    assert sum(r["passed"] for r in rows) / len(rows) >= TARGET, misses
