"""The embedding models this prototype knows how to run, and the settings each one needs.

Each model is pinned to one revision, so the same files are downloaded every time. The licence
was read from the model's own page on the date given. Check it again before changing a
revision: Sahai will be sold.
"""

from dataclasses import dataclass

DOWNLOAD_HOST = "https://huggingface.co"
MODELS_DIR = "models/embed"
FILES = {"model.onnx": "onnx/model.onnx", "tokenizer.json": "tokenizer.json"}  # local: remote


@dataclass(frozen=True)
class ModelCard:
    name: str  # folder name under models/embed
    repo: str
    revision: str
    licence: str
    licence_checked: str  # the day the licence was read from the model's page
    pooling: str  # "mean": average of the token vectors. "cls": the first token's vector
    query_prefix: str = ""  # text put before what the user said
    document_prefix: str = ""  # text put before a stored path
    max_tokens: int = 256  # longer texts are cut; windows and paths are far shorter

    @property
    def version(self) -> str:
        return f"{self.name}@{self.revision[:8]}"


KNOWN_MODELS = {
    card.name: card
    for card in (
        ModelCard(
            name="multilingual-e5-small",
            repo="intfloat/multilingual-e5-small",
            revision="614241f622f53c4eeff9890bdc4f31cfecc418b3",
            licence="MIT",
            licence_checked="2026-12-12",
            pooling="mean",
            # The model's page: use "query: " on both sides when the two texts are alike.
            query_prefix="query: ",
            document_prefix="query: ",
        ),
        ModelCard(
            name="paraphrase-multilingual-minilm-l12-v2",
            repo="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
            revision="e8f8c211226b894fcb81acc59f3b34ba3efd5f42",
            licence="Apache-2.0",
            licence_checked="2026-12-12",
            pooling="mean",
            max_tokens=128,  # the length it was trained with
        ),
        ModelCard(
            name="granite-embedding-97m-multilingual-r2",
            repo="ibm-granite/granite-embedding-97m-multilingual-r2",
            revision="d0638e6c9b1f30388df3fd3187951b547c422883",
            licence="Apache-2.0",
            licence_checked="2026-12-12",
            pooling="cls",
        ),
    )
}
