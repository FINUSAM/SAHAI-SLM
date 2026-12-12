"""Speech to text. Outside the core: the pipeline only ever takes text.

The prototype's web page uses the browser's recognizer (M3). The app uses Android's.
"""

from typing import Protocol


class SpeechToText(Protocol):
    def transcribe(self, audio: bytes, lang: str) -> str: ...
