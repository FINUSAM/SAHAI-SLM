"""The base models M4 fine-tunes: the full-precision weights behind the GGUF files in
modules/placer/known_models.py, pinned to one revision each.

The licence was read from each repository's model card on the date given. Check it again
before changing a revision: Sahai will be sold. The weights are downloaded on the training
machine only, never into this repository.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class BaseModel:
    name: str  # the same name as in modules/placer/known_models.py
    repo: str
    revision: str
    licence: str
    licence_checked: str
    weights_gb: float  # bf16 safetensors, as downloaded


BASE_MODELS = {
    m.name: m
    for m in (
        BaseModel("granite-4.2-3b", "ibm-granite/granite-4.2-3b",
                  "4e9c275e232f10211ec88644d106a1f6a1b60e06", "Apache-2.0", "2026-12-13", 7.3),
        BaseModel("smollm3-3b", "HuggingFaceTB/SmolLM3-3B",
                  "a07cc9a04f16550a088caea529712d1d335b0ac1", "Apache-2.0", "2026-12-13", 6.2),
        BaseModel("qwen3-1.7b", "Qwen/Qwen3-1.7B",
                  "70d244cc86ccca08cf5af4e1e306ecf908b1ad5e", "Apache-2.0", "2026-12-13", 4.1),
    )
}  # fmt: skip
