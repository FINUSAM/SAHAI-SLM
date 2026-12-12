"""Measures retrieval on the development cases: is every stored ID the answer needs offered?

A case passes when every node and person ID its expected answer uses is among the candidates:
parents, update targets, duplicates, linked items, blockers and people. That is what the
placer needs to give the right answer. Cases with a fixed candidate list run real retrieval
here too.

    python -m eval.retrieval_eval data/dev                      # the model in config.yaml
    python -m eval.retrieval_eval data/dev --model NAME         # another known model
    python -m eval.retrieval_eval data/dev --all-models         # compare them
    python -m eval.retrieval_eval data/dev --misses             # list what was missed
"""

import argparse
import time
from collections import defaultdict
from datetime import datetime

from core.config import Config, ModuleChoice, load_config, with_choices
from core.pipeline import Engine, build_engine, embedding_models
from core.text import said
from core.types import Hints, from_dict
from eval.cases import load_cases, tree_path

TARGET = 0.95
ID_FIELDS = ("parent_id", "existing_id", "target_id", "waiting_on", "blocked_by")


def needed_ids(case: dict) -> set[str]:
    """Every stored ID the expected answer names."""
    ids = set()
    for item in case["expected"]["items"]:
        ids |= {item[f] for f in ID_FIELDS if item.get(f)}
    return ids


def run(cases: list[dict], config: Config) -> list[dict]:
    """Retrieval for every case, each against a fresh in-memory copy of its seed tree."""
    engines: dict[str, Engine] = {}  # one per tree, reused across its cases
    rows = []
    for case in cases:
        if case["tree"] not in engines:
            tree_config = with_choices(config, store=ModuleChoice("sqlite"))
            tree_config.db_path, tree_config.seed_tree = ":memory:", str(tree_path(case["tree"]))
            engines[case["tree"]] = build_engine(tree_config)
        engine = engines[case["tree"]]
        hints = from_dict(Hints, case["rules_hints"])
        now = datetime.fromisoformat(case["now"])
        text = said(case["input"], case.get("answers"))
        found = engine.retriever.candidates(text, hints, now)
        offered = {h.node.id for h in found.nodes} | {p.id for p in found.people}
        missing = sorted(needed_ids(case) - offered)
        rows.append(
            {
                "id": case["id"], "tree": case["tree"], "case_type": case["case_type"],
                "passed": not missing, "missing": missing,
                "offered": len(found.nodes), "tree_size": len(engine.tree()),
            }
        )  # fmt: skip
    return rows


def summary(rows: list[dict], name: str) -> str:
    lines = [f"model: {name}"]
    by_tree: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        by_tree[row["tree"]].append(row)
    for tree, tree_rows in sorted(by_tree.items()):
        passed = sum(r["passed"] for r in tree_rows)
        offered = sum(r["offered"] for r in tree_rows) / len(tree_rows)
        lines.append(
            f"  {tree:<18} {passed:>3} of {len(tree_rows):<3} "
            f"({passed / len(tree_rows):.0%})  tree {tree_rows[0]['tree_size']} nodes, "
            f"{offered:.1f} offered on average"
        )
    passed = sum(r["passed"] for r in rows)
    verdict = "meets" if passed / len(rows) >= TARGET else "below"
    lines.append(f"  {'all':<18} {passed:>3} of {len(rows):<3} ({passed / len(rows):.0%})  "
                 f"{verdict} the {TARGET:.0%} target")  # fmt: skip
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("folder")
    parser.add_argument("--model")
    parser.add_argument("--all-models", action="store_true")
    parser.add_argument("--misses", action="store_true")
    args = parser.parse_args()

    config = load_config()
    if config.modules["retrieval"].use != "hybrid":
        raise SystemExit("config.yaml must use retrieval: hybrid for this measurement")
    embedder = config.modules["embedder"]
    names = embedding_models() if args.all_models else [args.model or embedder.options["model"]]
    cases = load_cases(args.folder)
    for name in names:
        start = time.time()
        model_config = with_choices(config, embedder=ModuleChoice("onnx", {"model": name}))
        rows = run(cases, model_config)
        print(summary(rows, name) + f"\n  ({time.time() - start:.0f} s)")
        if args.misses:
            for row in rows:
                if not row["passed"]:
                    print(f"    miss {row['id']:<5} {row['case_type']:<34} {row['missing']}")
        print()


if __name__ == "__main__":
    main()
