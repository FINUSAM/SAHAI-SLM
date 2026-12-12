"""A stand-in rules engine: it replays hints that were written down beforehand.

It resolves nothing itself. Give it the hints for each text it will see, for example the
`rules_hints` of the dev cases. Any other text gets empty hints. The real engine is built in M2.
"""

import json
from datetime import datetime
from pathlib import Path

from core.text import said
from core.types import Context, Hints, KnownName, from_dict, no_hints


class FakeRules:
    def __init__(self, hints_by_text: dict[str, Hints] | None = None):
        self.hints_by_text = hints_by_text or {}

    @classmethod
    def from_case_files(cls, folder: str) -> "FakeRules":
        """Read every *.jsonl case file in `folder` and remember what was said -> rules_hints."""
        table = {}
        for path in sorted(Path(folder).glob("*.jsonl")):
            for line in path.read_text().splitlines():
                if line.strip():
                    case = json.loads(line)
                    key = said(case["input"], case.get("answers"))
                    table[key] = from_dict(Hints, case["rules_hints"])
        return cls(table)

    def hints(
        self,
        text: str,
        known_names: list[KnownName],
        contexts: list[Context],
        now: datetime,
        tz: str,
    ) -> Hints:
        return self.hints_by_text.get(text, no_hints())
