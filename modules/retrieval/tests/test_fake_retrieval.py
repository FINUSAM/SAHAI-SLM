import json
from datetime import datetime

from core.types import no_hints
from modules.retrieval.fake import OfferEverything
from modules.store.memory_store import MemoryStore


def test_offers_every_open_node_and_every_person():
    store = MemoryStore()
    store.load_seed(json.load(open("data/seed_trees/demo_tree.json")))
    store.drop_node("T60")
    store.update_node("T40", {"status": "done"})
    candidates = OfferEverything(store).candidates("anything", no_hints(), datetime(2026, 12, 11))
    ids = [hit.node.id for hit in candidates.nodes]
    assert "IN" in ids and "P1" in ids  # the Inbox is always offered
    assert "T60" not in ids and "T40" not in ids  # dropped and done items are not
    assert [p.id for p in candidates.people] == ["PE7"]
