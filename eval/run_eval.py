"""Runs test cases through the pipeline and prints scores by case type.

    python -m eval.run_eval data/dev [--config config.yaml] [--json results.json]
    python -m eval.run_eval data/dev --placer llamacpp --model qwen3-1.7b [--passes 2]

Each case runs against a fresh copy of its seed tree, held in memory, with the modules that
config.yaml picks. With `placer: mock` the scores only show that the harness works: the mock
replays the expected answers.
"""

import argparse
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from core.config import ModuleChoice, load_config
from core.pipeline import Engine, build_engine
from core.types import Proposal, from_dict, to_dict
from eval.case_types import CASE_TYPES
from eval.cases import load_cases, tree_path
from eval.score import CHECKS, score


def run_case(engine: Engine, case: dict) -> tuple[dict[str, bool], dict]:
    previous = case.get("previous")
    result = engine.capture(
        text=case["input"],
        now=datetime.fromisoformat(case["now"]),
        tz=case["tz"],
        candidate_ids=case.get("candidates"),
        previous=from_dict(Proposal, previous) if previous else None,
        answers=case.get("answers"),
    )
    actual = to_dict(result.checked.proposal)
    stats = getattr(engine.placer, "stats", None)
    detail = {
        "proposal": actual,
        "flags": [to_dict(f) for f in result.checked.flags],
        "stats": to_dict(stats) if stats is not None else None,
    }
    return score(case["expected"], actual), detail


def run_all(
    cases: list[dict],
    config_path: str | None = None,
    placer: ModuleChoice | None = None,
    partial: str | None = None,
) -> list[dict]:
    """Score every case. Returns one row per case: id, case_type, checks, passed, detail.

    `placer` replaces the placer config.yaml picks. A model is loaded once and shared by the
    engines of all seed trees. With `partial`, each row is appended to that file as soon as it
    is scored, and cases already in it are not run again: a long model run can resume.
    """
    done = {}
    if partial and Path(partial).exists():
        for line in Path(partial).read_text().splitlines():
            if line.strip():
                row = json.loads(line)
                done[row["id"]] = row
    engines: dict[str, Engine] = {}
    shared_placer = None
    rows = []
    for case in cases:
        if case["id"] in done:
            rows.append(done[case["id"]])
            continue
        if case["tree"] not in engines:
            config = load_config(config_path)
            config.modules["store"] = ModuleChoice(use="memory")  # never touch the real database
            if placer is not None:
                config.modules["placer"] = placer
            config.seed_tree = str(tree_path(case["tree"]))
            engine = build_engine(config, placer=shared_placer)
            shared_placer = engine.placer
            engines[case["tree"]] = engine
        checks, detail = run_case(engines[case["tree"]], case)
        rows.append({"id": case["id"], "case_type": case["case_type"], "checks": checks,
                     "passed": all(checks.values()), **detail})  # fmt: skip
        if partial:
            with open(partial, "a") as f:
                f.write(json.dumps(rows[-1]) + "\n")
        print(f"{case['id']:<6} {'pass' if rows[-1]['passed'] else 'FAIL'}  "
              + " ".join(k for k, v in checks.items() if not v), flush=True)  # fmt: skip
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
    parser.add_argument("--placer", default=None, help="mock or llamacpp; default: config.yaml")
    parser.add_argument("--model", default=None, help="with --placer llamacpp")
    parser.add_argument("--passes", type=int, default=None, help="1 or 2")
    parser.add_argument("--only", default=None, help="comma-separated case IDs")
    parser.add_argument("--format", default=None, help="json or compact: how the model answers")
    parser.add_argument("--tuned", default=None,
                        help="a fine-tuned GGUF (M4); --model names its base model")  # fmt: skip
    args = parser.parse_args()
    cases = load_cases(args.folder)
    if args.only:
        wanted = set(args.only.split(","))
        cases = [c for c in cases if c["id"] in wanted]
    placer = None
    if args.tuned:
        args.placer, args.format = "llamacpp", "compact"
    if args.placer or args.model or args.passes or args.format:
        placer = load_config(args.config).modules["placer"]
        placer = ModuleChoice(use=args.placer or placer.use, options=dict(placer.options))
        if args.model:
            placer.options["model"] = args.model
        if args.passes:
            placer.options["passes"] = args.passes
        if args.format:
            placer.options["format"] = args.format
        if args.tuned:
            placer.options["tuned"] = args.tuned
    partial = args.json + ".partial" if args.json else None
    rows = run_all(cases, args.config, placer, partial)
    name = placer.use if placer else load_config(args.config).modules["placer"].use
    print(report(rows, name))
    if args.json:
        options = placer.options if placer else load_config(args.config).modules["placer"].options
        run = {"placer": name, "model": options.get("model") if name == "llamacpp" else None,
               "passes": int(options.get("passes", 1)),
               "format": options.get("format", "json") if name == "llamacpp" else None,
               "tuned": options.get("tuned"),
               "rows": rows}  # fmt: skip
        with open(args.json, "w") as f:
            json.dump(run, f, indent=1)
        Path(partial).unlink(missing_ok=True)


if __name__ == "__main__":
    main()
