"""Re-checks the answers stored in eval runs with the current validator, and scores them again.

    python -m eval.revalidate results/m2/*.json

Used when the validator changes while model runs are under way, so every run is scored by the
same validator. The model is not run again. The stored answers were already validated once,
so every ID in them exists; the whole tree is offered as candidates. The file is rewritten
with the new proposal, flags and checks; the old pass count and flags are kept as
"passed_as_run" and "flags_as_run", so running it again does not pile up flags.
"""

import json
import sys
from datetime import datetime
from pathlib import Path

from core.config import ModuleChoice, stand_ins, with_choices
from core.pipeline import Engine, build_engine
from core.text import said
from core.types import Proposal, from_dict, to_dict
from eval.cases import load_cases, tree_path
from eval.score import score


def revalidate(run: dict, cases: dict[str, dict]) -> dict:
    engines: dict[str, Engine] = {}
    for row in run["rows"]:
        case = cases[row["id"]]
        if case["tree"] not in engines:
            config = stand_ins(seed_tree=str(tree_path(case["tree"])))
            config = with_choices(config, rules=ModuleChoice("default"),
                                  validator=ModuleChoice("default"))  # fmt: skip
            engines[case["tree"]] = build_engine(config)
        engine = engines[case["tree"]]
        text = said(case["input"], case.get("answers"))
        now = datetime.fromisoformat(case["now"])
        hints = engine.rules.hints(text, engine.known_names(), engine.contexts(), now, case["tz"])
        everything = [n.id for n in engine.tree()] + [p.id for p in engine.people()]
        checked = engine.validator.check(
            from_dict(Proposal, row["proposal"]), text, hints,
            engine.fixed_candidates(everything), now, case["tz"],
        )  # fmt: skip
        row["passed_as_run"] = row.get("passed_as_run", row["passed"])
        row["flags_as_run"] = row.get("flags_as_run", row["flags"])
        row["proposal"] = to_dict(checked.proposal)
        row["flags"] = row["flags_as_run"] + [to_dict(f) for f in checked.flags]
        row["checks"] = score(case["expected"], row["proposal"])
        row["passed"] = all(row["checks"].values())
    return run


def main(paths: list[str]) -> None:
    cases = {c["id"]: c for c in load_cases("data/dev")}
    for path in paths:
        run = json.loads(Path(path).read_text())
        before = sum(r.get("passed_as_run", r["passed"]) for r in run["rows"])
        run = revalidate(run, cases)
        Path(path).write_text(json.dumps(run, indent=1))
        after = sum(r["passed"] for r in run["rows"])
        print(f"{path}: {before} passed as run, {after} with the current validator")


if __name__ == "__main__":
    main(sys.argv[1:])
