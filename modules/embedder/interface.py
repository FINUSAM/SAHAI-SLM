"""The embedder: texts in, one vector per text out. Every vector has `DIMENSIONS` numbers."""

from typing import Protocol

DIMENSIONS = 384  # must match node_vec in modules/store/schema.sql


class Embedder(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]: ...
