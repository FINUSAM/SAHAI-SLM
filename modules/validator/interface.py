"""The validator: plain code that checks the placer's proposal before the user sees it.

It makes sure IDs exist, type rules hold, stated items quote the input, and every date is one
the rules module resolved. It returns the corrected proposal and a list of flags saying what it
changed and what the user must confirm. The rules are in docs/SPEC.md, "Validation rules".
"""

from datetime import datetime
from typing import Protocol

from core.types import Candidates, CheckedProposal, Hints, Proposal


class Validator(Protocol):
    def check(
        self,
        proposal: Proposal,
        text: str,
        hints: Hints,
        candidates: Candidates,
        now: datetime,
        tz: str,
    ) -> CheckedProposal: ...
