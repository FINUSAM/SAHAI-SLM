"""Small text helpers shared by modules, so they all read the user's words the same way."""

import re


def said(text: str, answers: dict[str, str] | None = None) -> str:
    """Everything the user said in this capture: the input, then any clarification answers."""
    return " ".join([text, *(answers or {}).values()])


def normalize(text: str) -> str:
    """Lower case, no punctuation, single spaces. Used to compare a quote with the input."""
    return " ".join(re.sub(r"[^\w\s%]", " ", text.lower()).split())


def contains_words(haystack: str, needle: str) -> bool:
    """True when `needle` appears in `haystack` as whole words, ignoring case and punctuation.

    A possessive counts: "Mr X" is found in "Mr X's work".
    """
    return f" {normalize(needle)} " in f" {normalize(haystack)} "
