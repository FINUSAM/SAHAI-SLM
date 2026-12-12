"""What only the SQLite store has: the file, the schema, the keyword index, transactions."""

import json
from dataclasses import fields

import pytest

from core.tree_rules import TreeRuleError
from core.types import Node
from modules.embedder.interface import DIMENSIONS
from modules.store.sqlite_store import SqliteStore

DEMO = json.load(open("data/seed_trees/demo_tree.json"))


@pytest.fixture
def store():
    made = SqliteStore(":memory:")
    made.load_seed(DEMO)
    return made


def columns(store, table) -> list[str]:
    return [row["name"] for row in store.db.execute(f"pragma table_info({table})")]


def fts_titles(store, word) -> list[str]:
    rows = store.db.execute(
        "select title from node_fts where node_fts match ? order by rowid", (word,)
    ).fetchall()
    return [r["title"] for r in rows]


def test_nodes_table_has_exactly_the_fields_of_node(store):
    assert columns(store, "nodes") == [f.name for f in fields(Node)]


def test_every_table_in_the_spec_exists(store):
    assert columns(store, "people") == ["id", "name", "aliases", "domain_id"]
    assert columns(store, "contexts") == ["name", "aliases"]
    assert columns(store, "completions") == ["id", "node_id", "completed_at"]
    assert columns(store, "capture_log") == [
        "id", "raw_text", "now", "tz", "rules_hints", "candidates", "examples_used",
        "model_output", "answers", "final_output", "embedding", "model_version", "created_at"]  # fmt: skip
    assert columns(store, "edit_log") == [
        "id", "capture_id", "node_id", "action", "source", "before", "after", "created_at",
        "undone_at"]  # fmt: skip
    meta = dict(store.db.execute("select key, value from meta").fetchall())
    assert meta["schema_version"] == "1" and meta["tz"] == "Asia/Kolkata"


def test_the_tree_survives_closing_the_file(tmp_path):
    path = str(tmp_path / "sahai.db")
    first = SqliteStore(path)
    first.load_seed(DEMO)
    added = first.add_node({"type": "task", "parent_id": "P1", "title": "Buy a crib"})
    first.db.close()
    again = SqliteStore(path)
    assert again.get_node(added.id).path == "Personal > Baby preparation > Buy a crib"
    assert len(again.tree()) == len(DEMO["nodes"]) + 1
    assert again.add_node({"type": "task", "parent_id": "P1", "title": "next"}).id == "T90"


def test_keyword_index_follows_every_write(store):
    assert fts_titles(store, "hike") == ["HYQE"]  # found through its alias
    assert "Open new bank account" in fts_titles(store, "bank")
    node = store.add_node({"type": "task", "parent_id": "P1", "title": "Buy a crib"})
    assert fts_titles(store, "crib") == ["Buy a crib"]
    store.update_node(node.id, {"title": "Buy a cot"})
    assert fts_titles(store, "crib") == [] and fts_titles(store, "cot") == ["Buy a cot"]
    store.delete_node(node.id)
    assert fts_titles(store, "cot") == []


def test_keyword_index_sees_the_new_path_after_a_rename_above(store):
    store.update_node("D1", {"title": "Household"})
    assert "Open new bank account" in fts_titles(store, "path:Household")
    assert fts_titles(store, "path:Personal") == []


def test_a_stale_vector_is_removed_when_the_path_changes(store):
    import sqlite_vec

    vector = sqlite_vec.serialize_float32([0.1] * DIMENSIONS)
    for node_id in ("T88", "T40"):
        store.db.execute(
            "insert into node_vec (node_id, embedding, embedding_model_version) values (?, ?, ?)",
            (node_id, vector, "test"),
        )
    store.update_node("S1", {"title": "Money"})  # T88 is below S1, T40 is not
    left = [r["node_id"] for r in store.db.execute("select node_id from node_vec")]
    assert left == ["T40"]


def test_a_refused_change_leaves_the_database_untouched(store):
    rent = store.add_node({"type": "task", "parent_id": "S1", "title": "Rent"})
    store.add_node({"type": "subtask", "parent_id": rent.id, "title": "Receipt",
                    "repeat": "FREQ=MONTHLY"})  # fmt: skip
    edits_before = len(store.edits())
    with pytest.raises(TreeRuleError):
        store.update_node(rent.id, {"parent_id": "P1", "title": "Rent 2"})
    assert store.get_node(rent.id).title == "Rent"
    assert len(store.edits()) == edits_before
    assert fts_titles(store, "title:Rent") == ["Rent"]


def test_search_and_save_say_which_milestone_builds_them(store):
    with pytest.raises(NotImplementedError, match="M1"):
        store.search_keyword("bank", 5, ["task"])
    with pytest.raises(NotImplementedError, match="M3"):
        store.save([])
