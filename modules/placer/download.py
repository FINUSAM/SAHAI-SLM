"""Downloads a language model's GGUF file into models/llm/ (git-ignored).

    python -m modules.placer.download qwen3-1.7b
    python -m modules.placer.download --all

Each file is 1.3 to 2.3 GB. Only the model file comes down; nothing is sent.
"""

import shutil
import sys
import urllib.request
from pathlib import Path

from modules.placer.known_models import DOWNLOAD_HOST, KNOWN_LLMS, MODELS_DIR, LlmCard


def download(card: LlmCard, models_dir: str = MODELS_DIR) -> None:
    target = Path(models_dir) / card.file
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists() and target.stat().st_size == card.size_bytes:
        print(f"have  {target}")
        return
    url = f"{DOWNLOAD_HOST}/{card.repo}/resolve/{card.revision}/{card.file}"
    print(f"fetch {target}  ({card.size_bytes / 1e9:.2f} GB, {card.licence})")
    part = target.with_suffix(".part")  # so a broken download is not kept
    with urllib.request.urlopen(url) as response, part.open("wb") as out:
        shutil.copyfileobj(response, out)
    if part.stat().st_size != card.size_bytes:
        sys.exit(f"{target}: expected {card.size_bytes} bytes, got {part.stat().st_size}")
    part.rename(target)


if __name__ == "__main__":
    names = list(KNOWN_LLMS) if sys.argv[1:] == ["--all"] else sys.argv[1:]
    unknown = [n for n in names if n not in KNOWN_LLMS]
    if not names or unknown:
        known = ", ".join(KNOWN_LLMS)
        sys.exit(f"usage: python -m modules.placer.download <name>|--all\nknown: {known}")
    for name in names:
        download(KNOWN_LLMS[name])
