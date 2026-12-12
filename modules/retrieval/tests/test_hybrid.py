"""Hybrid retrieval with the stand-in embedder: the rules around the search, not its quality.

Search quality is measured on the development cases with the real model (make eval-retrieval).
"""

import json
from datetime import datetime

import pytest

from core.types import Hints, Hit, NameHint, Node, no_hints
from modules.embedder.fake import FakeEmbedder
from modules.retrieval.hybrid import HybridRetriever, Settings, done_since_utc, fuse
from modules.retrieval.words import keywords, windows
from modules.store.memory_store import MemoryStore
from modules.store.sqlite_store import SqliteStore

NOW = datetime.fromisoformat("2026-12-11T10:00:00+04:00")
SHOP = json.load(open("data/seed_trees/shop_owner_tree.json"))


@pytest.fixture(params=["sqlite", "memory"])
def retriever(request):
    store = SqliteStore(":memory:") if request.param == "sqlite" else MemoryStore()
    store.load_seed(SHOP)
    return HybridRetriever(store, FakeEmbedder())


def offered(candidates) -> list[str]:
    return [h.node.id for h in candidates.nodes]


def test_the_inbox_is_always_offered(retriever):
    assert "IN" in offered(retriever.candidates("zzz qqq", no_hints(), NOW))


def test_a_keyword_match_brings_its_ancestors(retriever):
    found = retriever.candidates("we ran out of flour", no_hints(), NOW)
    ids = offered(found)
    assert {"T1", "S1", "D1"} <= set(ids)  # the task, its stream, its domain
    assert {h.node.id: h.source for h in found.nodes}["S1"] in ("parent", "vector", "both")


def test_an_exact_name_from_the_rules_module_is_always_offered():
    store = MemoryStore()
    store.load_seed(SHOP)
    no_search = Settings(domains=0, projects=0, tasks=0, add_ancestors=False)
    hints = Hints(
        dates=[], repeats=[], names=[NameHint(text="karma counter", id="P1")], contexts=[]
    )
    found = HybridRetriever(store, FakeEmbedder(), no_search).candidates("zzz", hints, NOW)
    assert {h.node.id: h.source for h in found.nodes} == {"P1": "alias", "IN": "fixed"}


def test_done_items_are_offered_only_while_recent(retriever):
    ids = offered(retriever.candidates("saffron menu boards", no_hints(), NOW))
    assert "T8" in ids  # done on 6 December
    assert "T9" not in ids  # done in October


def test_dropped_items_are_not_offered_even_when_named(retriever):
    hints = Hints(
        dates=[], repeats=[], names=[NameHint(text="Website refresh", id="P3")], contexts=[]
    )
    assert "P3" not in offered(retriever.candidates("website refresh", hints, NOW))


def test_people_are_offered_by_name_alias_or_hint(retriever):
    assert [p.id for p in retriever.candidates("ask Shyma", no_hints(), NOW).people] == ["PE2"]
    assert [p.id for p in retriever.candidates("Menon will", no_hints(), NOW).people] == ["PE3"]
    assert retriever.candidates("ask Mr nobody", no_hints(), NOW).people == []  # "Mr" alone


def test_refresh_embeds_only_what_changed(retriever):
    assert retriever.refresh() == len(SHOP["nodes"]) - 2  # all but the Inbox and the dropped one
    assert retriever.refresh() == 0
    retriever.store.update_node("T6", {"title": "Apply for the licence change"})
    assert retriever.refresh() == 2  # the task and its subtask
    assert retriever.reindex() == len(SHOP["nodes"]) - 2


def test_each_level_keeps_at_most_its_limit():
    store = MemoryStore()
    store.load_seed(SHOP)
    tight = HybridRetriever(store, FakeEmbedder(), Settings(domains=1, projects=1, tasks=1,
                                                             add_ancestors=False))  # fmt: skip
    found = tight.candidates("order flour", no_hints(), NOW)
    types = [h.node.type for h in found.nodes]
    assert types.count("domain") == 1 and types.count("task") + types.count("subtask") == 1
    assert types.count("project") + types.count("stream") == 1 and "inbox" in types


def test_done_since_is_stored_utc_text():
    assert done_since_utc(NOW, 14) == "2026-11-27T06:00:00Z"


def test_fusion_puts_a_node_found_twice_first():
    def hit(node_id: str, source: str) -> Hit:
        node = Node(id=node_id, type="task", parent_id="S1", title=node_id, status="open",
                    path=node_id, created_at="", updated_at="")  # fmt: skip
        return Hit(node=node, score=1.0, source=source)

    merged = fuse([[hit("a", "vector"), hit("b", "vector")], [hit("b", "keyword")]])
    assert [h.node.id for h in merged] == ["b", "a"]
    assert merged[0].source == "both" and merged[1].source == "vector"


def test_keywords_drop_filler_and_repeats():
    assert keywords("so I need to pay the gas supplier and pay Shaima's wages") == [
        "pay", "gas", "supplier", "shaima", "wages",
    ]  # fmt: skip


def test_long_inputs_get_overlapping_windows():
    text = " ".join(f"w{i}" for i in range(50))
    pieces = windows(text, size=30, step=15)
    assert pieces[0] == text
    assert pieces[1].split()[0] == "w0" and pieces[2].split()[0] == "w15"
    assert all(len(p.split()) <= 30 for p in pieces[1:])
    assert pieces[-1].split()[-1] == "w49"
    assert windows("short text", 30, 15) == ["short text"]
