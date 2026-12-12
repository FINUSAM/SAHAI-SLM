"""Search, for both stores: which nodes can be found, vector order, keyword matches."""

import json

import pytest

from modules.embedder.interface import DIMENSIONS
from modules.store.memory_store import MemoryStore
from modules.store.sqlite_store import SqliteStore

SHOP = json.load(open("data/seed_trees/shop_owner_tree.json"))
TASKS = ["task", "subtask"]
LONG_AGO = "2000-01-01T00:00:00Z"
LAST_WEEK = "2026-12-01T00:00:00Z"  # T8 was done on 6 Dec, T9 in October


@pytest.fixture(params=["sqlite", "memory"])
def store(request):
    made = SqliteStore(":memory:") if request.param == "sqlite" else MemoryStore()
    made.load_seed(SHOP)
    return made


def axis(i: int) -> list[float]:
    """A unit vector along one axis: easy to reason about distances."""
    vec = [0.0] * DIMENSIONS
    vec[i] = 1.0
    return vec


def ids(hits) -> list[str]:
    return [h.node.id for h in hits]


def test_every_searchable_node_needs_a_vector_at_first(store):
    missing = ids_of(store.nodes_without_vectors("m1"))
    assert "IN" not in missing  # the Inbox is always offered, never searched
    assert "P3" not in missing  # dropped
    assert {"D1", "S1", "T1", "ST1", "T8"} <= set(missing)  # T8 is done but may still be found


def ids_of(nodes) -> list[str]:
    return [n.id for n in nodes]


def test_stored_vectors_count_only_for_their_model_version(store):
    store.put_vectors({n.id: axis(0) for n in store.nodes_without_vectors("m1")}, "m1")
    assert store.nodes_without_vectors("m1") == []
    assert len(store.nodes_without_vectors("m2")) > 0
    store.clear_vectors()
    assert len(store.nodes_without_vectors("m1")) > 0


def test_a_rename_clears_the_vectors_of_the_node_and_everything_under_it(store):
    store.put_vectors({n.id: axis(0) for n in store.nodes_without_vectors("m1")}, "m1")
    store.update_node("T6", {"title": "Apply for the licence amendment"})
    assert ids_of(store.nodes_without_vectors("m1")) == ["T6", "ST1"]


def test_a_move_clears_the_vectors_too(store):
    store.put_vectors({n.id: axis(0) for n in store.nodes_without_vectors("m1")}, "m1")
    store.update_node("T5", {"parent_id": "S1"})
    assert ids_of(store.nodes_without_vectors("m1")) == ["T5"]


def test_vector_search_returns_the_closest_first_and_only_the_types_asked(store):
    store.put_vectors({"T1": axis(0), "T2": axis(1), "T4": axis(2), "S1": axis(0)}, "m1")
    near_t1 = [0.9 if i == 0 else 0.0 for i in range(DIMENSIONS)]
    near_t1[1] = 0.3
    hits = store.search_vector(near_t1, 2, TASKS, LONG_AGO)
    assert ids(hits) == ["T1", "T2"]
    assert hits[0].score > hits[1].score
    assert hits[0].source == "vector"
    assert hits[0].score == pytest.approx(0.9 / (0.9**2 + 0.3**2) ** 0.5, abs=1e-5)


def test_done_nodes_are_found_only_when_done_since_the_cutoff(store):
    store.put_vectors({"T8": axis(0), "T9": axis(0)}, "m1")
    assert ids(store.search_vector(axis(0), 5, TASKS, LAST_WEEK)) == ["T8"]
    assert set(ids(store.search_vector(axis(0), 5, TASKS, LONG_AGO))) == {"T8", "T9"}


def test_keyword_search_matches_title_and_alias_words(store):
    assert "T1" in ids(store.search_keyword(["flour"], 5, TASKS, LONG_AGO))
    found = store.search_keyword(["karma"], 5, ["project"], LONG_AGO)  # an alias of P1
    assert ids(found) == ["P1"] and found[0].source == "keyword"


def test_keyword_search_ranks_more_matching_words_higher(store):
    hits = store.search_keyword(["order", "flour"], 5, TASKS, LONG_AGO)
    assert ids(hits)[0] == "T1"


def test_keyword_search_takes_any_text_without_breaking(store):
    for word in ['"', "OR", "*", "NEAR(", "flour)"]:
        store.search_keyword([word], 5, TASKS, LONG_AGO)  # no FTS5 syntax error
    assert store.search_keyword([], 5, TASKS, LONG_AGO) == []


def test_dropped_nodes_are_never_found(store):
    store.put_vectors({"P3": axis(0)}, "m1")  # even if a vector exists
    assert store.search_vector(axis(0), 5, ["project"], LONG_AGO) == []
    assert store.search_keyword(["website"], 5, ["project"], LONG_AGO) == []
