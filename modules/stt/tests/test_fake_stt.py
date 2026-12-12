from modules.stt.fake import FakeSpeechToText


def test_returns_the_text_it_was_given():
    assert FakeSpeechToText("bank done").transcribe(b"\x00\x01", "en-IN") == "bank done"
