"""The only file that wires modules together.

`build_engine` reads the config and picks one implementation per module. `Engine` then runs
the steps of a capture in order and passes manual tree edits to the store. Nothing here
decides anything about GTD: each decision belongs to a module.

The capture steps run up to the checked proposal. Review, saving, scheduling and the
capture log are added in M3.
"""

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from core.config import Config
from core.text import said
from core.types import (
    Candidates,
    CheckedProposal,
    Context,
    Hints,
    Hit,
    KnownName,
    Node,
    Person,
    Proposal,
)
from modules.embedder.fake import FakeEmbedder
from modules.embedder.interface import Embedder
from modules.embedder.known_models import KNOWN_MODELS
from modules.embedder.onnx import OnnxEmbedder
from modules.placer.interface import Placer
from modules.placer.known_models import KNOWN_LLMS
from modules.placer.llamacpp import LlamaCppPlacer, fixed_prompt_tokens
from modules.placer.mock import MockPlacer
from modules.retrieval.fake import OfferEverything
from modules.retrieval.hybrid import HybridRetriever, Settings
from modules.retrieval.interface import Retriever
from modules.rules.default import DefaultRules
from modules.rules.fake import FakeRules
from modules.rules.interface import RulesEngine
from modules.scheduler.fake import FakeScheduler
from modules.scheduler.interface import Scheduler
from modules.store.interface import Store
from modules.store.memory_store import MemoryStore
from modules.store.sqlite_store import SqliteStore
from modules.validator.default import DefaultValidator
from modules.validator.interface import Validator
from modules.validator.passthrough import Passthrough


@dataclass
class CaptureResult:
    """Everything one capture produced, so a caller can show or score each step."""

    text: str
    hints: Hints
    candidates: Candidates
    checked: CheckedProposal


@dataclass
class Engine:
    store: Store
    rules: RulesEngine
    embedder: Embedder
    retriever: Retriever
    placer: Placer
    validator: Validator
    scheduler: Scheduler
    passes: int = 1  # 2: the placer splits the message first (config: placer: passes)

    # --- capture ---

    def capture(
        self,
        text: str,
        now: datetime,
        tz: str,
        candidate_ids: list[str] | None = None,
        previous: Proposal | None = None,
        answers: dict[str, str] | None = None,
    ) -> CaptureResult:
        """Text in, checked proposal out. Nothing is saved.

        `now` and `tz` are the moment and time zone the user spoke in; all dates come from them.
        `candidate_ids` replaces retrieval with a fixed list (used by test cases).
        `previous` and `answers` are set when the user answers a clarification question.
        """
        everything_said = said(text, answers)  # a date or a quote may come from an answer
        hints = self.rules.hints(
            everything_said, self.known_names(), self.store.contexts(), now, tz
        )
        if candidate_ids is not None:
            candidates = self.fixed_candidates(candidate_ids)
        elif self.passes == 2 and hasattr(self.placer, "split"):
            # Two passes: the model cuts the message into parts, and each part gets its own
            # retrieval, so a long message with several items finds a parent for each.
            parts = [everything_said, *self.placer.split(text)]
            candidates = _merge([self.retriever.candidates(p, hints, now) for p in parts])
        else:
            candidates = self.retriever.candidates(everything_said, hints, now)
        proposal = self.placer.propose(text, hints, candidates, now, tz, [], previous, answers)
        checked = self.validator.check(proposal, everything_said, hints, candidates, now, tz)
        return CaptureResult(text=text, hints=hints, candidates=candidates, checked=checked)

    def known_names(self) -> list[KnownName]:
        """Every title, person name and alias the rules module may match exactly."""
        names = [
            KnownName(id=n.id, kind="node", name=n.title, aliases=n.aliases)
            for n in self.store.tree()
            if n.type != "inbox"
        ]
        names += [
            KnownName(id=p.id, kind="person", name=p.name, aliases=p.aliases)
            for p in self.store.people()
        ]
        return names

    def fixed_candidates(self, ids: list[str]) -> Candidates:
        nodes = {n.id: n for n in self.store.tree()}
        people = {p.id: p for p in self.store.people()}
        unknown = [i for i in ids if i not in nodes and i not in people]
        if unknown:
            raise KeyError(f"candidate IDs not in the tree: {unknown}")
        return Candidates(
            nodes=[Hit(node=nodes[i], score=1.0, source="fixed") for i in ids if i in nodes],
            people=[people[i] for i in ids if i in people],
        )

    # --- the tree, for the API's manual edits ---

    def tz(self) -> str:
        return self.store.tz()

    def tree(self) -> list[Node]:
        return self.store.tree()

    def people(self) -> list[Person]:
        return self.store.people()

    def contexts(self) -> list[Context]:
        return self.store.contexts()

    def get_node(self, node_id: str) -> Node:
        return self.store.get_node(node_id)

    def add_node(self, fields: dict) -> Node:
        return self.store.add_node(fields, source="manual")

    def update_node(self, node_id: str, changes: dict) -> Node:
        return self.store.update_node(node_id, changes, source="manual")

    def drop_node(self, node_id: str) -> Node:
        return self.store.drop_node(node_id, source="manual")

    def delete_node(self, node_id: str) -> None:
        self.store.delete_node(node_id, source="manual")

    def reindex(self) -> int:
        """Embed the whole tree again, for example after a model change. Returns the count."""
        if not hasattr(self.retriever, "reindex"):
            return 0  # the stand-in retriever keeps no index
        return self.retriever.reindex()


# --- choosing implementations ------------------------------------------------------------------


def embedding_models() -> list[str]:
    """The names config.yaml may give under `embedder: model:`."""
    return list(KNOWN_MODELS)


def language_models() -> list[str]:
    """The names config.yaml may give under `placer: model:`."""
    return list(KNOWN_LLMS)


def language_model_file(name: str) -> str:
    return KNOWN_LLMS[name].file


def language_model_prefix_tokens(name: str, answer_format: str = "json") -> int:
    """Tokens in the fixed part of the placer's prompt, for the phone benchmark."""
    return fixed_prompt_tokens(name, format=answer_format)


def _merge(found: list[Candidates]) -> Candidates:
    """One candidate list from several retrievals: each node once, with its best score."""
    best: dict[str, Hit] = {}
    for candidates in found:
        for hit in candidates.nodes:
            if hit.node.id not in best or hit.score > best[hit.node.id].score:
                best[hit.node.id] = hit
    people = {p.id: p for candidates in found for p in candidates.people}
    return Candidates(nodes=list(best.values()), people=list(people.values()))


def build_engine(
    config: Config, store: Store | None = None, placer: Placer | None = None
) -> Engine:
    """Build an engine from the config. Pass `store` or `placer` to reuse one already built
    (a language model takes seconds to load and a gigabyte or more of memory)."""
    store = store or _build_store(config)
    embedder = _build_embedder(config)
    return Engine(
        store=store,
        rules=_build_rules(config),
        embedder=embedder,
        retriever=_build_retriever(config, store, embedder),
        placer=placer or _build_placer(config),
        validator=_build_validator(config),
        scheduler=_build_scheduler(config),
        passes=int(config.modules["placer"].options.get("passes", 1)),
    )


def _build_store(config: Config) -> Store:
    choice = config.modules["store"]
    if choice.use == "memory":
        store: Store = MemoryStore(default_tz=config.tz)
    elif choice.use == "sqlite":
        if config.db_path != ":memory:":
            Path(config.db_path).parent.mkdir(parents=True, exist_ok=True)
        store = SqliteStore(config.db_path, default_tz=config.tz)
    else:
        raise _unknown("store", choice.use, ["sqlite", "memory"])
    is_new = all(node.type == "inbox" for node in store.tree())
    if is_new and config.seed_tree:
        store.load_seed(json.loads(Path(config.seed_tree).read_text()))
    return store


def _build_rules(config: Config) -> RulesEngine:
    choice = config.modules["rules"]
    if choice.use == "fake":
        cases = choice.options.get("cases")
        return FakeRules.from_case_files(cases) if cases else FakeRules()
    if choice.use == "default":
        return DefaultRules()
    raise _unknown("rules", choice.use, ["default", "fake"])


def _build_embedder(config: Config) -> Embedder:
    choice = config.modules["embedder"]
    if choice.use == "fake":
        return FakeEmbedder()
    if choice.use == "onnx":
        return OnnxEmbedder.named(choice.options["model"])
    raise _unknown("embedder", choice.use, ["fake", "onnx"])


def _build_retriever(config: Config, store: Store, embedder: Embedder) -> Retriever:
    choice = config.modules["retrieval"]
    if choice.use == "fake":
        return OfferEverything(store)
    if choice.use == "hybrid":
        return HybridRetriever(store, embedder, Settings(**choice.options))
    raise _unknown("retrieval", choice.use, ["fake", "hybrid"])


def _build_placer(config: Config) -> Placer:
    choice = config.modules["placer"]
    if choice.use == "mock":
        cases = choice.options.get("cases")
        return MockPlacer.from_case_files(cases) if cases else MockPlacer()
    if choice.use == "llamacpp":
        options = {k: v for k, v in choice.options.items() if k not in ("passes", "cases")}
        return LlamaCppPlacer(**options)
    raise _unknown("placer", choice.use, ["llamacpp", "mock"])


def _build_validator(config: Config) -> Validator:
    choice = config.modules["validator"]
    if choice.use == "passthrough":
        return Passthrough()
    if choice.use == "default":
        return DefaultValidator()
    raise _unknown("validator", choice.use, ["default", "passthrough"])


def _build_scheduler(config: Config) -> Scheduler:
    choice = config.modules["scheduler"]
    if choice.use == "fake":
        return FakeScheduler()
    raise _unknown("scheduler", choice.use, ["fake"])


def _unknown(module: str, name: str, available: list[str]) -> ValueError:
    return ValueError(
        f"config.yaml asks for {module}: {name}, but only {', '.join(available)} exist so far"
    )
