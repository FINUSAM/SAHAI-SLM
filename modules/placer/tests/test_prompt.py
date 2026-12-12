from datetime import datetime

from modules.placer.prompt import EXAMPLES, INSTRUCTIONS, request_text
from modules.placer.tests.test_codec import HINTS, LABELS

NOW = datetime.fromisoformat("2026-12-11T10:00:00+05:30")


def test_the_request_shows_labels_not_ids():
    text = request_text("pay rent", LABELS, HINTS, NOW, "Asia/Kolkata")
    assert "Now: Friday 2026-12-11 10:00 (Asia/Kolkata)" in text
    assert 'stream "Bills"' in text and "S1" not in text
    assert 'T1 "Monday" = Mon 2026-12-14' in text
    assert 'T2 "5 pm" = time 17:00' in text
    assert 'R1 "every month on the 5th" = monthly on day 5, next 2027-01-05' in text
    assert 'Contexts: "call" -> calls' in text
    assert text.endswith('Message: "pay rent"')


def test_the_inbox_is_listed_last():
    lines = request_text("x", LABELS, HINTS, NOW, "Asia/Kolkata").splitlines()
    candidates = [
        line for line in lines if line.split(" ")[0][:1] == "C" or line.startswith("INBOX")
    ]
    candidates = [line for line in candidates if not line.startswith(("Candidates", "Contexts"))]
    assert candidates[-1].startswith("INBOX")


def test_the_fixed_part_is_loaded():
    assert INSTRUCTIONS.startswith("You turn one dictated message")
    assert len(EXAMPLES) == 6
