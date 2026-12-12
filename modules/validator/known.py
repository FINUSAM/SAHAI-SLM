"""What the validator may look up: the candidates the placer saw, and the proposal itself.

The placer can only name nodes and people it was offered, so an ID that is not among the
candidates is treated as unknown, even if it exists elsewhere in the tree.
"""

from core.types import INBOX_ID, Candidates, Item, Node, Person, Proposal

INBOX = Node(id=INBOX_ID, type="inbox", parent_id=None, title="Inbox", status="open",
             path="Inbox", created_at="", updated_at="")  # fmt: skip


class Known:
    def __init__(self, candidates: Candidates, proposal: Proposal):
        self.nodes: dict[str, Node] = {h.node.id: h.node for h in candidates.nodes}
        self.nodes.setdefault(INBOX_ID, INBOX)
        self.people: dict[str, Person] = {p.id: p for p in candidates.people}
        self.proposal = proposal

    def node(self, node_id: str | None) -> Node | None:
        return self.nodes.get(node_id) if node_id else None

    def item(self, ref: str | None) -> Item | None:
        if not ref:
            return None
        return next((i for i in self.proposal.items if i.ref == ref), None)

    def person_named(self, name: str) -> Person | None:
        """A candidate person with this name or alias, ignoring case."""
        wanted = name.strip().lower()
        for person in self.people.values():
            if wanted in [n.lower() for n in [person.name, *person.aliases]]:
                return person
        return None

    def new_person_refs(self) -> set[str]:
        return {p.ref for p in self.proposal.new_people}

    def parent_type(self, item: Item) -> str | None:
        """The type of the node an item will sit under, stored or new in the same proposal."""
        if item.parent_ref:
            parent = self.item(item.parent_ref)
            return parent.type if parent else None
        node = self.node(item.parent_id)
        return node.type if node else None

    def grandparent_type(self, item: Item) -> str | None:
        if item.parent_ref:
            parent = self.item(item.parent_ref)
            return self.parent_type(parent) if parent else None
        node = self.node(item.parent_id)
        grandparent = self.node(node.parent_id) if node else None
        return grandparent.type if grandparent else None

    def is_ancestor(self, maybe_ancestor: str, node_id: str | None) -> bool:
        """True when `maybe_ancestor` is `node_id` itself or above it in the tree."""
        seen = set()
        while node_id and node_id not in seen:
            if node_id == maybe_ancestor:
                return True
            seen.add(node_id)
            node = self.node(node_id)
            node_id = node.parent_id if node else None
        return False
