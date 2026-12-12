"""The structure rules of the GTD tree, as plain functions with no storage behind them.

The store uses them for manual edits and the validator will use them for proposals, so the
rules are written once. They come from docs/decision_rules.md section 10 and the data model
part of docs/SPEC.md.
"""

from core.types import Node

PATH_SEPARATOR = " > "

# child type -> the parent types it may sit under. None means "no parent": the top of the tree.
ALLOWED_PARENTS: dict[str, tuple[str | None, ...]] = {
    "domain": (None,),
    "inbox": (None,),
    "project": ("domain",),
    "stream": ("domain",),
    "task": ("project", "stream", "inbox"),
    "subtask": ("task",),
}

# Which nodes can be marked done. A stream never finishes; a domain is an area, not work.
CAN_BE_DONE = ("project", "task", "subtask")

# Which nodes have no gtd_bucket at all.
NO_BUCKET = ("domain", "stream", "inbox")


class TreeRuleError(ValueError):
    """An edit that would break the structure rules."""


def parent_allowed(child_type: str, parent_type: str | None) -> bool:
    return parent_type in ALLOWED_PARENTS[child_type]


def make_path(parent_path: str | None, title: str) -> str:
    """Titles from the top of the tree down to the node itself, joined by ' > '."""
    return title if parent_path is None else parent_path + PATH_SEPARATOR + title


def sits_in_stream(node_type: str, parent: Node | None, grandparent: Node | None) -> bool:
    """True for a task directly in a stream and for a subtask of such a task."""
    if node_type == "task":
        return parent is not None and parent.type == "stream"
    if node_type == "subtask":
        return grandparent is not None and grandparent.type == "stream"
    return False


def node_errors(node: Node, parent: Node | None, grandparent: Node | None) -> list[str]:
    """Every structure rule `node` breaks, given the parent and grandparent it would have.

    Checks the node on its own. Whether IDs exist and whether links form a loop is for the
    caller, which can see the rest of the tree.
    """
    errors = []
    parent_type = parent.type if parent else None
    if not parent_allowed(node.type, parent_type):
        allowed = " or ".join(p or "the top of the tree" for p in ALLOWED_PARENTS[node.type])
        errors.append(
            f"a {node.type} must sit under {allowed}, not under {parent_type or 'nothing'}"
        )

    if node.status == "done" and node.type not in CAN_BE_DONE:
        errors.append(f"a {node.type} cannot be marked done")
    if node.type == "stream" and node.due:
        errors.append("a stream has no due date")
    if node.outcome and node.type != "project":
        errors.append(f"only a project has an outcome, not a {node.type}")

    if node.gtd_bucket and node.type in NO_BUCKET:
        errors.append(f"a {node.type} has no gtd_bucket")
    if node.type == "project" and node.gtd_bucket not in (None, "project"):
        errors.append("a project's gtd_bucket is 'project'")
    if node.type in ("task", "subtask") and node.gtd_bucket == "project":
        errors.append(f"a {node.type} cannot have the 'project' bucket")

    if node.repeat and not sits_in_stream(node.type, parent, grandparent):
        errors.append("only a task or subtask inside a stream can repeat")
    if node.repeat_from and not node.repeat:
        errors.append("repeat_from needs a repeat rule")
    return errors
