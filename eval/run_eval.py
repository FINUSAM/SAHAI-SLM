"""Runs test cases through the pipeline and prints scores by case type.

    python -m eval.run_eval data/dev [--config config.yaml] [--json results.json]

Each case runs against a fresh copy of its seed tree, held in memory, with the modules that
config.yaml picks. With `placer: mock` the scores only show that the harness works: the mock
replays the expected answers.
"""

import argparse
import json
from collections import defaultdict
from datetime import datetime

from core.config import ModuleChoice, load_config
from core.pipeline import Engine, build_engine
from core.types import Proposal, from_dict, to_dict
from eval.case_types import CASE_TYPES
from eval.cases import load_cases, tree_path
from eval.score import CHECKS, score


def run_case(engine: Engine, case: dict) -> dict[str, bool]:
    previous = case.get("previous")
    result = engine.capture(
        text=case["input"],
        now=datetime.fromisoformat(case["now"]),
        tz=case["tz"],
        candidate_ids=case.get("candidates"),
        previous=from_dict(Proposal, previous) if previous else None,
        answers=case.get("answers"),
    )
    return score(case["expected"], to_dict(result.checked.proposal))


def run_all(cases: list[dict], config_path: str | None = None) -> list[dict]:
    """Score every case. Returns one row per case: id, case_type, checks, passed."""
    engines: dict[str, Engine] = {}
    rows = []
    for case in cases:
        if case["tree"] not in engines:
            config = load_config(config_path)
            config.modules["store"] = ModuleChoice(use="memory")  # never touch the real database
            config.seed_tree = str(tree_path(case["tree"]))
            engines[case["tree"]] = build_engine(config)
        checks = run_case(engines[case["tree"]], case)
        rows.append({"id": case["id"], "case_type": case["case_type"], "checks": checks,
                     "passed": all(checks.values())})  # fmt: skip
    return rows


def report(rows: list[dict], placer: str) -> str:
    lines = [f"placer: {placer}    cases: {len(rows)}", ""]
    by_type = defaultdict(list)
    for row in rows:
        by_type[row["case_type"]].append(row)
    lines.append(f"{'case type':<38}{'cases':>6}{'passed':>8}")
    for case_type in CASE_TYPES:
        group = by_type.get(case_type.slug, [])
        passed = sum(r["passed"] for r in group)
        failed = [r["id"] for r in group if not r["passed"]]
        note = f"   failed: {', '.join(failed)}" if failed else ""
        lines.append(f"{case_type.label:<38}{len(group):>6}{passed:>8}{note}")
    lines.append("")
    lines.append(f"{'check':<38}{'yes':>6}{'rate':>8}")
    for check in CHECKS:
        yes = sum(r["checks"][check] for r in rows)
        lines.append(f"{check:<38}{yes:>6}{yes / len(rows):>8.0%}")
    passed = sum(r["passed"] for r in rows)
    lines.append("")
    lines.append(f"all checks passed: {passed} of {len(rows)} cases")
    if placer == "mock":
        lines.append("Note: the mock placer replays the expected answers. This run only shows")
        lines.append("that the pipeline and the scoring work. It says nothing about a model.")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", nargs="?", default="data/dev")
    parser.add_argument("--config", default=None)
    parser.add_argument("--json", default=None, help="also write one row per case to this file")
    args = parser.parse_args()
    rows = run_all(load_cases(args.folder), args.config)
    print(report(rows, load_config(args.config).modules["placer"].use))
    if args.json:
        with open(args.json, "w") as f:
            json.dump(rows, f, indent=2)


if __name__ == "__main__":
    main()
