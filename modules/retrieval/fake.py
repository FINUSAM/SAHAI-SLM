"""A stand-in retriever: it offers every open node and every person, whatever the text says.

That only works on small trees, and it never misses, so it says nothing about search quality.
The real hybrid search (vectors + keywords + aliases) is built in M1.
"""

from core.types import Candidates, Hints, Hit
from modules.store.interface import Store


class OfferEverything:
    def __init__(self, store: Store):
        self.store = store

    def candidates(self, text: str, hints: Hints) -> Candidates:
        nodes = [n for n in self.store.tree() if n.status == "open"]
        return Candidates(
            nodes=[Hit(node=n, score=1.0, source="fixed") for n in nodes],
            people=self.store.people(),
        )
