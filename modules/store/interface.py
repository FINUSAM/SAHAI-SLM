"""The store: the user's GTD tree, the people, the contexts and the logs, in one place.

Other modules use only this interface and the shared types.
"""

from typing import Protocol

from core.types import CaptureRecord, Context, Hit, Item, NewPerson, Node, Person


class NotFound(KeyError):
    """No node (or capture) with that ID."""


class Store(Protocol):
    # --- the tree (M0) ---

    def tz(self) -> str:
        """The user's default time zone, as an IANA name."""
        ...

    def load_seed(self, seed: dict) -> None:
        """Fill an empty store from a seed tree (see contracts/seed_tree.schema.json)."""
        ...

    def tree(self) -> list[Node]:
        """Every node, parents before their children, with its path."""
        ...

    def get_node(self, node_id: str) -> Node:
        """One node. Raises NotFound."""
        ...

    def add_node(self, fields: dict, source: str = "manual") -> Node:
        """Create a node from `type`, `title`, `parent_id` and any optional fields.

        Raises TreeRuleError when the result would break a structure rule.
        """
        ...

    def update_node(self, node_id: str, changes: dict, source: str = "manual") -> Node:
        """Change fields of a node. A value of None clears the field.

        Renaming or moving a node rebuilds its path and the paths of everything under it.
        Raises NotFound or TreeRuleError.
        """
        ...

    def drop_node(self, node_id: str, source: str = "manual") -> Node:
        """Set the node's status to 'dropped'. Nothing is removed."""
        ...

    def delete_node(self, node_id: str, source: str = "manual") -> None:
        """Remove a node that has no children, and clear links that point at it."""
        ...

    def people(self) -> list[Person]: ...

    def contexts(self) -> list[Context]: ...

    def find_people(self, name: str) -> list[Person]:
        """People whose name or alias is exactly `name`, ignoring case."""
        ...

    def edits(self) -> list[dict]:
        """The edit log, oldest first: node_id, action, source, before, after, created_at."""
        ...

    # --- search (M1) ---
    # A node can be found when it is open, or done at or after `done_since` (UTC ISO text).
    # Dropped nodes and the Inbox are never returned. `types` lists the node types wanted.

    def nodes_without_vectors(self, version: str) -> list[Node]:
        """Searchable nodes with no stored vector, or one made by another model version.

        A rename or a move clears the vectors of the node and everything under it, so they
        show up here until they are embedded again.
        """
        ...

    def put_vectors(self, vectors: dict[str, list[float]], version: str) -> None:
        """Store one vector per node ID, replacing any older one."""
        ...

    def clear_vectors(self) -> None:
        """Forget every stored vector, for a full reindex."""
        ...

    def search_vector(
        self, vec: list[float], k: int, types: list[str], done_since: str
    ) -> list[Hit]:
        """The k nodes whose vectors are closest to `vec`, closest first. Score: cosine."""
        ...

    def search_keyword(
        self, words: list[str], k: int, types: list[str], done_since: str
    ) -> list[Hit]:
        """The k nodes whose title, aliases or notes best match any of `words`, best first."""
        ...

    def similar_captures(self, vec: list[float], k: int) -> list[CaptureRecord]: ...

    # --- saving a reviewed proposal (M3) ---

    def save(
        self,
        items: list[Item],
        new_people: list[NewPerson] = (),
        capture_id: str | None = None,
        next_due: dict[str, str] | None = None,
    ) -> dict[str, str]:
        """Apply the items the user kept, all or nothing (modules/store/save_ops.py).

        Returns each ref, of items and of new people, with its stored ID. Every change is
        logged in the edit log with `capture_id`. `next_due` holds the next due date, from the
        rules module, of each repeating task being completed (by item ref).
        """
        ...

    # --- the capture log (M3) ---

    def log_capture(self, record: CaptureRecord) -> None:
        """Write a capture, or replace the record with the same ID (a later round of it)."""
        ...

    def get_capture(self, capture_id: str) -> CaptureRecord:
        """Raises NotFound when there is none."""
        ...

    def captures(self, limit: int = 20) -> list[CaptureRecord]:
        """The most recent captures, newest first."""
        ...
