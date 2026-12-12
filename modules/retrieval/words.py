"""How retrieval cuts the user's text into pieces: word windows for vector search, and the
words worth looking up in the keyword index."""

import re

_WORD = re.compile(r"[\w']+")

# Words that say nothing about where an item belongs. Dictated speech is full of them.
STOP_WORDS = frozenset(
    """
    a an and are as at be been but by can could did do does doing done for from get go going
    had has have having he her here him his how i i'd i'll i'm i've if in into is it it's its
    just let let's like me my need needs not now of off on one or our out over really so some
    something that that's the their them then there these they thing things this those to too
    up us very want was we were what when where which while who will with would you your
    also add another any anything basically ok okay maybe actually same time today tomorrow
    yesterday task tasks work under new make made put please should must about after before
    again all am more most much only other same still than well yes no
    """.split()
)


def words(text: str) -> list[str]:
    return _WORD.findall(text.lower())


def keywords(text: str) -> list[str]:
    """The distinct words of `text` that are not stop words, in the order they first appear."""
    seen: dict[str, None] = {}
    for word in words(text):
        word = word.removesuffix("'s")
        if word not in STOP_WORDS and len(word) > 1:
            seen.setdefault(word, None)
    return list(seen)


def windows(text: str, size: int, step: int) -> list[str]:
    """The whole text, plus overlapping windows of `size` words when it is longer than that.

    Speech transcripts often have no sentence breaks, and one vector for a long brain-dump
    blurs its topics together. Each window gets its own vector.
    """
    all_words = text.split()
    pieces = [text]
    if len(all_words) > size:
        for start in range(0, len(all_words) - size + step, step):
            pieces.append(" ".join(all_words[start : start + size]))
    return pieces
