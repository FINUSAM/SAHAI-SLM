"""The language models the placer can run, pinned to one revision each.

All are instruct models of 1.5 to 3 billion parameters in GGUF, 4-bit (Q4_K_M), from the
publisher's own repository or the llama.cpp project's. The licence was read from each model's
own page on the date given. Check it again before changing a revision: Sahai will be sold.

Left out, and why (checked 2026-12-12):
- Llama 3.2 1B/3B: the Llama licence has conditions for commercial use.
- LFM 1.7B: LFM Open License, with a revenue limit.
- Qwen2.5-3B: Qwen Research licence, no commercial use.
- Gemma 4 E2B: Apache-2.0, but its smallest GGUF (3.35 GB) is over the 2 GB download limit.
- Phi-4-mini: 3.8B, above the size range in docs/SPEC.md.
"""

from dataclasses import dataclass

DOWNLOAD_HOST = "https://huggingface.co"
MODELS_DIR = "models/llm"


@dataclass(frozen=True)
class LlmCard:
    name: str
    repo: str
    revision: str
    file: str  # the GGUF file in the repository, saved under MODELS_DIR with the same name
    size_bytes: int
    licence: str
    licence_checked: str
    parameters: str

    @property
    def version(self) -> str:
        return f"{self.name}@{self.revision[:8]}"


KNOWN_LLMS = {
    card.name: card
    for card in (
        LlmCard(
            name="qwen3-1.7b",
            repo="ggml-org/Qwen3-1.7B-GGUF",
            revision="daeb8e2d528a760970442092f6bf1e55c3b659eb",
            file="Qwen3-1.7B-Q4_K_M.gguf",
            size_bytes=1_282_439_264,
            licence="Apache-2.0",
            licence_checked="2026-12-12",
            parameters="1.7B",
        ),
        LlmCard(
            name="smollm3-3b",
            repo="ggml-org/SmolLM3-3B-GGUF",
            revision="4965cb60b150737b68a0408c36aeefb65078f894",
            file="SmolLM3-Q4_K_M.gguf",
            size_bytes=1_915_305_312,
            licence="Apache-2.0",
            licence_checked="2026-12-12",
            parameters="3B",
        ),
        LlmCard(
            name="granite-4.2-3b",
            repo="ibm-granite/granite-4.2-3b-GGUF",
            revision="c40945d71cd90f249a56985e8155551a9188dc30",
            file="granite-4.2-3b-Q4_K_M.gguf",
            size_bytes=2_244_011_552,
            licence="Apache-2.0",
            licence_checked="2026-12-12",
            parameters="3B",
        ),
    )
}
