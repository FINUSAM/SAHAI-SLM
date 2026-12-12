import json

import pytest

from modules.placer.grammar import SPLIT_GRAMMAR, build_grammar
from modules.placer.prompt import EXAMPLES
from modules.placer.tests.test_codec import HINTS, LABELS

llama_cpp = pytest.importorskip("llama_cpp")


def test_the_grammar_parses_in_llama_cpp():
    for text in (build_grammar(LABELS, ["calls"]), SPLIT_GRAMMAR):
        llama_cpp.LlamaGrammar.from_string(text, verbose=False)


def test_only_offered_labels_appear():
    grammar = build_grammar(LABELS, [c.context for c in HINTS.contexts])
    assert '"\\"T2\\""' in grammar and '"\\"T3\\""' not in grammar
    assert '"\\"R1\\""' in grammar and '"\\"P1\\""' in grammar


def test_a_request_with_no_dates_has_no_date_fields():
    from core.types import Candidates, no_hints
    from modules.placer.labels import make_labels

    grammar = build_grammar(make_labels(Candidates(nodes=[], people=[]), no_hints(), "x"), [])
    assert '\\"due\\": "' not in grammar and "repeat ::=" not in grammar
    llama_cpp.LlamaGrammar.from_string(grammar, verbose=False)


def test_the_worked_examples_are_written_in_grammar_key_order():
    from modules.placer.codec import RAW_ITEM_KEYS

    for _, answer in EXAMPLES:
        for item in json.loads(answer)["items"]:
            keys = list(item)
            assert keys == sorted(keys, key=RAW_ITEM_KEYS.index), keys
