"""Reading test cases and the seed trees they run against."""

import json
from pathlib import Path

SEED_TREES_DIR = Path("data/seed_trees")


def load_cases(folder: str) -> list[dict]:
    """Every case in every *.jsonl file of `folder`, in file order."""
    cases = []
    for path in sorted(Path(folder).glob("*.jsonl")):
        for line in path.read_text().splitlines():
            if line.strip():
                cases.append(json.loads(line))
    return cases


def tree_path(name: str) -> Path:
    return SEED_TREES_DIR / f"{name}.json"
