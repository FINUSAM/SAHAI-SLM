"""The placer: decides what the input means and where each item goes.

In the real engine this is the small language model. It gets the text, the hints from the
rules module and the candidates from retrieval, and returns a proposal. It never saves
anything: the validator checks the proposal and the user approves it.
"""

from datetime import datetime
from typing import Protocol

from core.types import Candidates, CaptureRecord, Hints, Proposal


class Placer(Protocol):
    def propose(
        self,
        text: str,
        hints: Hints,
        candidates: Candidates,
        now: datetime,
        tz: str,
        examples: list[CaptureRecord] = (),  # similar past corrections
        previous: Proposal | None = None,  # set when answering a clarification
        answers: dict[str, str] | None = None,
    ) -> Proposal: ...
