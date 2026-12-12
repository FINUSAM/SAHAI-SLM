"""The real embedder. Skipped when the model files have not been downloaded (make models)."""

from pathlib import Path

import pytest

from modules.embedder.interface import DIMENSIONS
from modules.embedder.known_models import KNOWN_MODELS, MODELS_DIR

INSTALLED = [n for n in KNOWN_MODELS if (Path(MODELS_DIR) / n / "model.onnx").exists()]


def test_every_known_model_has_a_checked_licence_and_a_pinned_revision():
    for card in KNOWN_MODELS.values():
        assert card.licence in ("MIT", "Apache-2.0"), card.name
        assert card.licence_checked and len(card.revision) == 40
        assert card.pooling in ("mean", "cls")


def test_a_missing_model_says_how_to_get_it(tmp_path):
    from modules.embedder.onnx import ModelFilesMissing, OnnxEmbedder

    with pytest.raises(ModelFilesMissing, match="make models"):
        OnnxEmbedder.named("multilingual-e5-small", models_dir=str(tmp_path))


@pytest.mark.skipif(not INSTALLED, reason="no embedding model downloaded")
@pytest.mark.parametrize("name", INSTALLED)
def test_vectors_have_the_right_size_and_unit_length(name):
    from modules.embedder.onnx import OnnxEmbedder

    embedder = OnnxEmbedder.named(name)
    texts = ["Personal > Money admin > Pay electricity bill", "pay the current bill", "x"]
    vectors = embedder.embed(texts)
    assert len(vectors) == 3 and all(len(v) == DIMENSIONS for v in vectors)
    for v in vectors:
        assert sum(x * x for x in v) == pytest.approx(1.0, abs=1e-4)
    # Padding a batch must not change a text's vector.
    alone = embedder.embed(["x"])[0]
    assert alone == pytest.approx(vectors[2], abs=1e-4)


@pytest.mark.skipif(not INSTALLED, reason="no embedding model downloaded")
@pytest.mark.parametrize("name", INSTALLED)
def test_related_texts_are_closer_than_unrelated_ones(name):
    from modules.embedder.onnx import OnnxEmbedder

    embedder = OnnxEmbedder.named(name)
    query = embedder.embed(["install grafana on the new servers"], "query")[0]
    near, far = embedder.embed(["PIH > Server monitoring rollout", "Family > Baby preparation"])

    def cosine(a, b):
        return sum(x * y for x, y in zip(a, b, strict=True))

    assert cosine(query, near) > cosine(query, far)
