"""A stand-in validator: it returns the proposal unchanged, with no flags.

Use it to test other modules without validation getting in the way. The real one is built in M2.
"""

from datetime import datetime

from core.types import Candidates, CheckedProposal, Hints, Proposal


class Passthrough:
    def check(
        self,
        proposal: Proposal,
        text: str,
        hints: Hints,
        candidates: Candidates,
        now: datetime,
        tz: str,
    ) -> CheckedProposal:
        return CheckedProposal(proposal=proposal, flags=[])
