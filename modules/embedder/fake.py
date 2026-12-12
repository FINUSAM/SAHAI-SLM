"""A stand-in embedder with no model: the same text always gives the same vector.

The vectors carry no meaning, so similar texts are not close to each other. It is only good
for testing code that stores and passes vectors around.
"""

import hashlib
import math

from modules.embedder.interface import DIMENSIONS


class FakeEmbedder:
    version = "fake-hash-1"

    def embed(self, texts: list[str], role: str = "document") -> list[list[float]]:
        return [_vector(text) for text in texts]


def _vector(text: str) -> list[float]:
    numbers: list[float] = []
    counter = 0
    while len(numbers) < DIMENSIONS:
        digest = hashlib.sha256(f"{counter}:{text}".encode()).digest()
        numbers += [byte / 255.0 - 0.5 for byte in digest]
        counter += 1
    numbers = numbers[:DIMENSIONS]
    length = math.sqrt(sum(n * n for n in numbers))
    return [n / length for n in numbers]
