"""Short per-request labels for everything the model may point at.

The model never sees a stored ID, a date or a repeat rule. It sees C1, C2, ... for candidate
nodes, P1, ... for people, T1, ... for the dates and R1, ... for the repeats the rules module
found, and INBOX for the Inbox. Node labels are handed out in a shuffled order, seeded by the
input, so the same input always gets the same labels and the model cannot learn that "C1" is
the best match.
"""

import random
from dataclasses import dataclass

from core.tree_rules import ALLOWED_PARENTS
from core.types import INBOX_ID, Candidates, DateHint, Hints, Node, Person, RepeatHint

INBOX_LABEL = "INBOX"
CAN_HOLD_ITEMS = ("domain", "project", "stream", "task", "inbox")  # a subtask holds nothing
_INBOX = Node(id=INBOX_ID, type="inbox", parent_id=None, title="Inbox", status="open",
              path="Inbox", created_at="", updated_at="")  # fmt: skip


@dataclass
class Labels:
    nodes: dict[str, Node]  # label -> node, INBOX included
    people: dict[str, Person]
    dates: dict[str, DateHint]
    repeats: dict[str, RepeatHint]

    def node_label(self, node_id: str) -> str | None:
        return next((k for k, n in self.nodes.items() if n.id == node_id), None)

    def person_label(self, person_id: str) -> str | None:
        return next((k for k, p in self.people.items() if p.id == person_id), None)

    def parent_labels(self) -> list[str]:
        return [k for k, n in self.nodes.items() if n.type in CAN_HOLD_ITEMS]

    def parent_labels_for(self, child_type: str) -> list[str]:
        """Labels of the candidates a new node of `child_type` may sit under (tree rules)."""
        allowed = ALLOWED_PARENTS[child_type]
        return [k for k, n in self.nodes.items() if n.type in allowed]

    def item_labels(self) -> list[str]:
        """Labels an update, a duplicate or a link may name: every candidate but the Inbox."""
        return [k for k in self.nodes if k != INBOX_LABEL]


def make_labels(candidates: Candidates, hints: Hints, seed: str) -> Labels:
    nodes = [h.node for h in candidates.nodes if h.node.id != INBOX_ID]
    order = list(range(1, len(nodes) + 1))
    random.Random(seed).shuffle(order)
    by_label = {f"C{n}": node for n, node in zip(order, nodes, strict=True)}
    inbox = next((h.node for h in candidates.nodes if h.node.id == INBOX_ID), None)
    by_label[INBOX_LABEL] = inbox or _INBOX  # always offered: the place for what fits nowhere
    return Labels(
        nodes=by_label,
        people={f"P{i}": p for i, p in enumerate(candidates.people, 1)},
        dates={f"T{i}": d for i, d in enumerate(hints.dates, 1)},
        repeats={f"R{i}": r for i, r in enumerate(hints.repeats, 1)},
    )
