from datetime import datetime

from core.types import Candidates, Proposal, no_hints
from modules.validator.passthrough import Passthrough


def test_returns_the_proposal_unchanged_with_no_flags():
    proposal = Proposal(intent="query", items=[])
    checked = Passthrough().check(
        proposal, "what is due", no_hints(), Candidates(nodes=[], people=[]),
        datetime.fromisoformat("2026-12-11T10:00:00+05:30"), "Asia/Kolkata",
    )  # fmt: skip
    assert checked.proposal is proposal and checked.flags == []
