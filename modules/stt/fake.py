"""A stand-in recognizer: it ignores the audio and returns the text it was given."""


class FakeSpeechToText:
    def __init__(self, text: str = ""):
        self.text = text

    def transcribe(self, audio: bytes, lang: str) -> str:
        return self.text
