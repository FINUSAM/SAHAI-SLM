"""Every seed tree in data/seed_trees must match its schema and load into both stores."""

import json
from pathlib import Path

import pytest

from core.contracts import schema_errors
from modules.store.memory_store import MemoryStore
from modules.store.sqlite_store import SqliteStore

SEED_TREES = sorted(Path("data/seed_trees").glob("*.json"))


@pytest.mark.parametrize("path", SEED_TREES, ids=lambda p: p.stem)
def test_every_seed_tree_matches_its_schema_and_loads_into_both_stores(path):
    seed = json.loads(path.read_text())
    assert seed["name"] == path.stem
    assert schema_errors("seed_tree", seed) == []
    for store in (SqliteStore(":memory:"), MemoryStore()):
        store.load_seed(seed)
        tree = store.tree()
        assert len(tree) == len(seed["nodes"])
        by_id = {n.id: n for n in tree}
        for node in tree:  # the path is the parent's path plus the node's own title
            parent = by_id.get(node.parent_id)
            assert node.path == (f"{parent.path} > {node.title}" if parent else node.title)
