"""Retrieval: find the nodes and people in the user's tree that an input might be about.

The model may only name what retrieval offers, so a miss here cannot be repaired later.
"""

from typing import Protocol

from core.types import Candidates, Hints


class Retriever(Protocol):
    def candidates(self, text: str, hints: Hints) -> Candidates: ...
