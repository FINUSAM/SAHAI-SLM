import math

from modules.embedder.fake import FakeEmbedder
from modules.embedder.interface import DIMENSIONS


def test_one_vector_per_text_of_the_right_size_and_length():
    vectors = FakeEmbedder().embed(["pay the bill", "call the bank", ""])
    assert len(vectors) == 3
    for vector in vectors:
        assert len(vector) == DIMENSIONS
        assert math.isclose(sum(x * x for x in vector), 1.0, rel_tol=1e-9)


def test_same_text_same_vector_and_different_text_different_vector():
    embedder = FakeEmbedder()
    assert embedder.embed(["pay the bill"]) == embedder.embed(["pay the bill"])
    assert embedder.embed(["pay the bill"]) != embedder.embed(["pay the bills"])
