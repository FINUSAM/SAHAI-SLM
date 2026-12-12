from core.text import contains_words, normalize, said


def test_said_joins_the_input_and_the_answers():
    assert said("work on my work") == "work on my work"
    assert (
        said("work on my work", {"new_1": "the PIH rollout"}) == "work on my work the PIH rollout"
    )


def test_normalize_ignores_case_punctuation_and_extra_spaces():
    assert normalize("  Call the BANK,  on Monday. ") == "call the bank on monday"
    assert normalize("80% is done") == "80% is done"


def test_contains_words_matches_whole_words_only():
    assert contains_words("add a task under hike to test it", "hike")
    assert not contains_words("I went hiking", "hike")
    assert contains_words("the exporter install is now Mr X's work", "Mr X")
    assert contains_words("Remind me, at 5 PM!", "at 5 pm")
    assert not contains_words("open a new bank account", "bank accounts")
