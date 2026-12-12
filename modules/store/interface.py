"""The store: the user's GTD tree, the people, the contexts and the logs, in one place.

Other modules use only this interface and the shared types.
"""

from typing import Protocol

from core.types import CaptureRecord, Context, Hit, Item, NewPerson, Node, Person


class NotFound(KeyError):
    """No node with that ID."""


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

    def search_vector(self, vec: list[float], k: int, types: list[str]) -> list[Hit]: ...

    def search_keyword(self, query: str, k: int, types: list[str]) -> list[Hit]: ...

    def similar_captures(self, vec: list[float], k: int) -> list[CaptureRecord]: ...

    # --- saving a reviewed proposal (M3) ---

    def save(self, items: list[Item], new_people: list[NewPerson] = ()) -> list[str]: ...

    def log_capture(self, record: CaptureRecord) -> None: ...
