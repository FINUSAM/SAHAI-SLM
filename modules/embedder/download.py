"""Downloads an embedding model's files into models/embed/<name>/ (git-ignored).

    python -m modules.embedder.download multilingual-e5-small
    python -m modules.embedder.download --all

Each model is about 400 to 500 MB. Only model files come down; nothing is sent.
"""

import shutil
import sys
import urllib.request
from pathlib import Path

from modules.embedder.known_models import DOWNLOAD_HOST, FILES, KNOWN_MODELS, MODELS_DIR, ModelCard


def download(card: ModelCard, models_dir: str = MODELS_DIR) -> None:
    folder = Path(models_dir) / card.name
    folder.mkdir(parents=True, exist_ok=True)
    for local_name, remote_path in FILES.items():
        target = folder / local_name
        if target.exists():
            print(f"have  {target}")
            continue
        url = f"{DOWNLOAD_HOST}/{card.repo}/resolve/{card.revision}/{remote_path}"
        print(f"fetch {target}  ({card.licence})")
        part = target.with_suffix(target.suffix + ".part")  # so a broken download is not kept
        with urllib.request.urlopen(url) as response, part.open("wb") as out:
            shutil.copyfileobj(response, out)
        part.rename(target)


if __name__ == "__main__":
    names = list(KNOWN_MODELS) if sys.argv[1:] == ["--all"] else sys.argv[1:]
    unknown = [n for n in names if n not in KNOWN_MODELS]
    if not names or unknown:
        sys.exit(
            "usage: python -m modules.embedder.download <name>|--all\n"
            f"known: {', '.join(KNOWN_MODELS)}"
        )
    for name in names:
        download(KNOWN_MODELS[name])
