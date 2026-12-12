"""Hybrid retrieval: vector search and keyword search over the tree, merged, per level.

For one input:
1. Embed any node that has no vector yet (new, renamed, moved, or made by another model).
2. Embed the whole input and its word windows; pick out its keywords.
3. For each level (domains; projects and streams; tasks and subtasks), search both indexes
   and merge the two rankings by reciprocal rank fusion. Keep the top few of each level.
4. Add the nodes the rules module named exactly (titles and aliases), the ancestors of every
   node kept (so a new item can go next to a match), and the Inbox.
5. Offer the people named in the input, by name or alias, or by the rules module.

A node can be offered when it is open, or done within the last `done_days` days.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from core.text import contains_words
from core.types import INBOX_ID, Candidates, Hints, Hit, Node, Person
from modules.embedder.interface import Embedder
from modules.retrieval.words import keywords, windows
from modules.store.interface import NotFound, Store

LEVELS = (
    ("domains", ("domain",)),
    ("projects", ("project", "stream")),
    ("tasks", ("task", "subtask")),
)
TITLES = frozenset({"mr", "mrs", "ms", "dr", "sir", "madam", "uncle", "aunty"})


@dataclass
class Settings:
    domains: int = 3  # how many of each level to keep
    projects: int = 5
    tasks: int = 8
    window_words: int = 30
    window_step: int = 15
    done_days: int = 14  # "recently completed"
    add_ancestors: bool = True  # also offer the parent, grandparent... of each node kept
    depth: int = 3  # each index is asked for depth x the level's limit before merging
    fusion_k: int = 60  # the usual constant of reciprocal rank fusion


class HybridRetriever:
    def __init__(self, store: Store, embedder: Embedder, settings: Settings | None = None):
        self.store = store
        self.embedder = embedder
        self.settings = settings or Settings()

    def candidates(self, text: str, hints: Hints, now: datetime) -> Candidates:
        self.refresh()
        s = self.settings
        done_since = done_since_utc(now, s.done_days)
        vectors = self.embedder.embed(windows(text, s.window_words, s.window_step), "query")
        words = keywords(text)

        chosen: dict[str, Hit] = {}
        for level, types in LEVELS:
            limit = getattr(s, level)
            by_vector = _best_per_node(
                [
                    self.store.search_vector(v, limit * s.depth, list(types), done_since)
                    for v in vectors
                ]
            )
            by_keyword = self.store.search_keyword(words, limit * s.depth, list(types), done_since)
            for hit in fuse([by_vector, by_keyword], s.fusion_k)[:limit]:
                chosen.setdefault(hit.node.id, hit)

        for name in hints.names:
            node = self._findable(name.id, done_since)
            if node:
                chosen.setdefault(node.id, Hit(node=node, score=1.0, source="alias"))
        if s.add_ancestors:
            for hit in list(chosen.values()):
                for ancestor in self._ancestors(hit.node, done_since):
                    chosen.setdefault(ancestor.id, Hit(node=ancestor, score=0.0, source="parent"))
        inbox = self.store.get_node(INBOX_ID)
        chosen.setdefault(INBOX_ID, Hit(node=inbox, score=0.0, source="fixed"))
        return Candidates(nodes=list(chosen.values()), people=self._people(text, hints))

    def refresh(self) -> int:
        """Embed every node that needs it. Returns how many were embedded."""
        missing = self.store.nodes_without_vectors(self.embedder.version)
        if missing:
            vectors = self.embedder.embed([document_text(n) for n in missing], "document")
            self.store.put_vectors(
                {n.id: v for n, v in zip(missing, vectors, strict=True)}, self.embedder.version
            )
        return len(missing)

    def reindex(self) -> int:
        """Throw away every vector and embed the whole tree again."""
        self.store.clear_vectors()
        return self.refresh()

    def _findable(self, node_id: str, done_since: str) -> Node | None:
        try:
            node = self.store.get_node(node_id)
        except NotFound:
            return None  # a person's ID, or a node deleted since the hint was made
        recent = node.status == "done" and (node.completed_at or "") >= done_since
        return node if node.status == "open" or recent else None

    def _ancestors(self, node: Node, done_since: str) -> list[Node]:
        found = []
        while node.parent_id:
            node = self.store.get_node(node.parent_id)
            if self._findable(node.id, done_since):
                found.append(node)
        return found

    def _people(self, text: str, hints: Hints) -> list[Person]:
        named = {h.id for h in hints.names}
        return [p for p in self.store.people() if p.id in named or _person_named(p, text)]


def document_text(node: Node) -> str:
    """What is embedded for a node: its path, and its aliases if it has any."""
    if node.aliases:
        return f"{node.path} ({', '.join(node.aliases)})"
    return node.path


def done_since_utc(now: datetime, days: int) -> str:
    """The earliest completion time that still counts as recent, as stored: UTC ISO text."""
    return (now - timedelta(days=days)).astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def fuse(rankings: list[list[Hit]], k: int = 60) -> list[Hit]:
    """Reciprocal rank fusion: each ranking gives 1 / (k + rank) to each node in it.

    Scores from different indexes are not comparable; ranks are. A node found by both
    indexes is marked "both".
    """
    scores: dict[str, float] = {}
    hits: dict[str, Hit] = {}
    sources: dict[str, set[str]] = {}
    for ranking in rankings:
        for rank, hit in enumerate(ranking, start=1):
            node_id = hit.node.id
            scores[node_id] = scores.get(node_id, 0.0) + 1.0 / (k + rank)
            hits.setdefault(node_id, hit)
            sources.setdefault(node_id, set()).add(hit.source)
    order = sorted(scores, key=lambda node_id: -scores[node_id])
    return [
        Hit(
            node=hits[node_id].node,
            score=scores[node_id],
            source="both" if len(sources[node_id]) > 1 else hits[node_id].source,
        )
        for node_id in order
    ]


def _best_per_node(rankings: list[list[Hit]]) -> list[Hit]:
    """One ranking from several: each node keeps its best score from any window."""
    best: dict[str, Hit] = {}
    for ranking in rankings:
        for hit in ranking:
            if hit.node.id not in best or hit.score > best[hit.node.id].score:
                best[hit.node.id] = hit
    return sorted(best.values(), key=lambda h: -h.score)


def _person_named(person: Person, text: str) -> bool:
    """The person's whole name or an alias is in the text, or a distinctive word of it is."""
    names = [person.name, *person.aliases]
    if any(contains_words(text, name) for name in names):
        return True
    parts = {w for name in names for w in name.lower().split() if w not in TITLES and len(w) > 2}
    return any(contains_words(text, part) for part in parts)
