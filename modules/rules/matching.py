"""Whole-phrase matching of names and trigger words, ignoring case and punctuation.

A known name matches only as a whole: a whole title, a whole person name or a whole alias.
"New bank account" does not match "Open new bank account". Where two names overlap, the
longer one wins. The words returned are the user's own, as written in the text.
"""

import re
from dataclasses import dataclass

_TOKEN = re.compile(r"[\w%]+")


@dataclass
class Match:
    start: int
    end: int
    key: str  # what matched: an ID, or a context name


def tokens(text: str) -> list[tuple[str, int, int]]:
    return [(m.group(0).lower(), m.start(), m.end()) for m in _TOKEN.finditer(text)]


def find_phrases(text: str, phrases: list[tuple[str, str]]) -> list[Match]:
    """Each (phrase, key) found in `text` as whole words. Longest first, no overlaps."""
    words = tokens(text)
    found: list[Match] = []
    for phrase, key in phrases:
        wanted = [w for w, _, _ in tokens(phrase)]
        if not wanted:
            continue
        for i in range(len(words) - len(wanted) + 1):
            if [w for w, _, _ in words[i : i + len(wanted)]] == wanted:
                found.append(Match(words[i][1], words[i + len(wanted) - 1][2], key))
    kept: list[Match] = []
    for f in sorted(found, key=lambda f: (-(f.end - f.start), f.start)):
        if all(f.end <= k.start or f.start >= k.end for k in kept):
            kept.append(f)
    return sorted(kept, key=lambda f: f.start)
