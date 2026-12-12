from modules.rules.matching import find_phrases


def test_whole_words_only_and_any_case():
    got = find_phrases("Call the Bank now", [("bank", "S1"), ("ban", "X")])
    assert [(m.key, m.start, m.end) for m in got] == [("S1", 9, 13)]


def test_the_longest_phrase_wins():
    got = find_phrases("the new bank account", [("bank", "S1"), ("new bank account", "T88")])
    assert [m.key for m in got] == ["T88"]


def test_no_overlaps_but_several_matches():
    got = find_phrases("bank and gym", [("bank", "S1"), ("gym", "S4")])
    assert [m.key for m in got] == ["S1", "S4"]
