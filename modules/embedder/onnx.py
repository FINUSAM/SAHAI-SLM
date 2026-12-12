"""The real embedder: a small multilingual sentence-embedding model run by ONNX Runtime.

The phone runs the same model file with ONNX Runtime too, so both give the same vectors.

Steps for each text: add the model's prefix, split into tokens, run the model, pool the token
vectors into one vector, and scale it to length 1.
"""

from pathlib import Path

import numpy as np
import onnxruntime
from tokenizers import Tokenizer

from modules.embedder.interface import DIMENSIONS, ROLES
from modules.embedder.known_models import KNOWN_MODELS, MODELS_DIR, ModelCard

BATCH_SIZE = 32


class ModelFilesMissing(FileNotFoundError):
    pass


class OnnxEmbedder:
    def __init__(self, card: ModelCard, models_dir: str = MODELS_DIR):
        folder = Path(models_dir) / card.name
        for file_name in ("model.onnx", "tokenizer.json"):
            if not (folder / file_name).exists():
                raise ModelFilesMissing(
                    f"{folder / file_name} is missing. Run: make models MODEL={card.name}"
                )
        self.card = card
        self.version = card.version
        self.tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=card.max_tokens)
        self.tokenizer.no_padding()  # padding is done below, per batch
        self.session = onnxruntime.InferenceSession(
            str(folder / "model.onnx"), providers=["CPUExecutionProvider"]
        )
        self.input_names = {i.name for i in self.session.get_inputs()}

    @classmethod
    def named(cls, name: str, models_dir: str = MODELS_DIR) -> "OnnxEmbedder":
        if name not in KNOWN_MODELS:
            raise ValueError(f"unknown embedding model {name!r}; known: {', '.join(KNOWN_MODELS)}")
        return cls(KNOWN_MODELS[name], models_dir)

    def embed(self, texts: list[str], role: str = "document") -> list[list[float]]:
        if role not in ROLES:
            raise ValueError(f"role must be one of {ROLES}, not {role!r}")
        prefix = self.card.query_prefix if role == "query" else self.card.document_prefix
        vectors: list[list[float]] = []
        for start in range(0, len(texts), BATCH_SIZE):
            batch = [prefix + text for text in texts[start : start + BATCH_SIZE]]
            vectors += self._embed_batch(batch)
        return vectors

    def _embed_batch(self, texts: list[str]) -> list[list[float]]:
        encoded = [self.tokenizer.encode(text) for text in texts]
        longest = max(len(e.ids) for e in encoded)
        ids = np.zeros((len(texts), longest), dtype=np.int64)
        mask = np.zeros((len(texts), longest), dtype=np.int64)
        for row, e in enumerate(encoded):
            ids[row, : len(e.ids)] = e.ids
            mask[row, : len(e.ids)] = 1  # padded positions stay 0 and are ignored
        inputs = {"input_ids": ids, "attention_mask": mask}
        if "token_type_ids" in self.input_names:
            inputs["token_type_ids"] = np.zeros_like(ids)
        token_vectors = self.session.run(None, inputs)[0]  # batch x tokens x DIMENSIONS
        pooled = _pool(token_vectors, mask, self.card.pooling)
        assert pooled.shape[1] == DIMENSIONS, pooled.shape
        return _unit_length(pooled).tolist()


def _pool(token_vectors: np.ndarray, mask: np.ndarray, pooling: str) -> np.ndarray:
    if pooling == "cls":
        return token_vectors[:, 0, :]
    if pooling == "mean":
        weights = mask[:, :, None].astype(token_vectors.dtype)
        return (token_vectors * weights).sum(axis=1) / weights.sum(axis=1)
    raise ValueError(f"unknown pooling {pooling!r}")


def _unit_length(vectors: np.ndarray) -> np.ndarray:
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)
