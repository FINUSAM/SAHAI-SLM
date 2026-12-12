"""The embedder: texts in, one vector per text out. Every vector has `DIMENSIONS` numbers."""

from typing import Protocol

DIMENSIONS = 384  # must match node_vec in modules/store/schema.sql

# What a text is. Some models embed what the user said ("query") differently from what is
# stored and searched ("document").
ROLES = ("document", "query")


class Embedder(Protocol):
    version: str  # model name and revision. Stored beside each vector, so a model change shows

    def embed(self, texts: list[str], role: str = "document") -> list[list[float]]:
        """One unit-length vector per text. `role` is one of ROLES."""
        ...
