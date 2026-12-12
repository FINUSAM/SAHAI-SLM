"""A stand-in placer with no model.

For a text it has a written answer for, it returns that answer: this is how the dev cases
run through the pipeline before any model exists. For any other text it does the one safe
thing: it files the whole text as a single item in the Inbox, for the user to sort by hand.
"""

import json
from datetime import datetime
from pathlib import Path

from core.types import INBOX_ID, Candidates, CaptureRecord, Hints, Item, Proposal, from_dict


class MockPlacer:
    def __init__(self, replies: dict[str, Proposal] | None = None):
        self.replies = replies or {}

    @classmethod
    def from_case_files(cls, folder: str) -> "MockPlacer":
        """Read every *.jsonl case file in `folder` and remember input (+ answers) -> expected."""
        replies = {}
        for path in sorted(Path(folder).glob("*.jsonl")):
            for line in path.read_text().splitlines():
                if line.strip():
                    case = json.loads(line)
                    key = reply_key(case["input"], case.get("answers"))
                    replies[key] = from_dict(Proposal, case["expected"])
        return cls(replies)

    def propose(
        self,
        text: str,
        hints: Hints,
        candidates: Candidates,
        now: datetime,
        tz: str,
        examples: list[CaptureRecord] = (),
        previous: Proposal | None = None,
        answers: dict[str, str] | None = None,
    ) -> Proposal:
        reply = self.replies.get(reply_key(text, answers))
        return reply if reply is not None else whole_text_to_inbox(text)


def reply_key(text: str, answers: dict[str, str] | None) -> str:
    """A clarification round repeats the first round's text, so the answers join the key."""
    return text if not answers else text + "\n" + json.dumps(answers, sort_keys=True)


def whole_text_to_inbox(text: str) -> Proposal:
    item = Item(
        ref="new_1",
        action="create",
        type="task",
        source_span=text,
        parent_id=INBOX_ID,
        title=text[:80],
        gtd_bucket="inbox",
        is_suggested=False,
    )
    return Proposal(intent="capture", items=[item])
