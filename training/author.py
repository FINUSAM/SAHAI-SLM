"""Turns hand-written training cases into full cases, checked like the development set.

Cases are written short, in YAML, one file per tree and batch (data/train/src/*.yaml):

    tree: train_founder
    now: "2027-01-05T09:30:00+05:30"     # every case's moment, unless a case gives its own
    cases:
      - k: single_item_existing_project  # the case type
        in: need to print the question papers by Friday
        out: |
          + task "print the question papers" P3 "Print the question papers" due=T1

`out` is the expected answer in the model's compact format (modules/placer/compact.py), with
real IDs where the model would write a C label (P3, S1, T40, INBOX), real person IDs (PE2)
where it would write a P label, and T1, T2, ... / R1, ... for the dates and repeats the rules
module finds in the message, in the order they appear. A clarification round adds `answers`
(by ref) and `previous` (the first round's answer, in the same form).

This script runs the real rules module for the hints, decodes the answer, lets the real
validator fill what is rule-made (09:00 defaults, buckets), and runs eval.check_cases on the
result. A case the validator would change, or the checker refuses, is an error: the label must
already be what the rules say.

    python -m training.author data/train/src data/train/cases
"""

import json
import sys
from datetime import datetime
from pathlib import Path

import yaml

from core.config import stand_ins
from core.pipeline import Engine, build_engine
from core.text import said
from core.types import INBOX_ID, Candidates, Hit, to_dict
from eval.cases import tree_path
from eval.check_cases import check_case
from modules.placer import compact
from modules.placer.codec import decode
from modules.placer.labels import INBOX_LABEL, Labels
from modules.rules.default import DefaultRules
from modules.validator.default import DefaultValidator

_engines: dict[str, Engine] = {}


def engine_for(tree: str) -> Engine:
    if tree not in _engines:
        _engines[tree] = build_engine(stand_ins(seed_tree=str(tree_path(tree))))
    return _engines[tree]


# Flags that describe a correct answer rather than a fault in it.
INFORMATIONAL = {"needs_confirmation"}


def expand(case: dict, tree: str, default_now: str, case_id: str) -> tuple[dict, list[str]]:
    """One written case -> (full case, problems)."""
    engine = engine_for(tree)
    now_text = case.get("now", default_now)
    now = datetime.fromisoformat(now_text)
    tz = case.get("tz", engine.tz())
    answers = case.get("answers")
    text = said(case["in"], answers)
    hints = DefaultRules().hints(text, engine.known_names(), engine.contexts(), now, tz)
    labels = _identity_labels(engine, hints)
    everything = Candidates(
        nodes=[Hit(node=n, score=1.0, source="fixed") for n in engine.tree()],
        people=engine.people(),
    )
    problems: list[str] = []
    try:
        shown = decode(compact.parse(case["out"].strip() + "\nend"), labels)
    except Exception as error:  # noqa: BLE001  any reading error is the author's to fix
        return {}, [f"cannot read out: {error}"]
    checked = DefaultValidator().check(shown, text, hints, everything, now, tz)
    problems += [
        f"validator: {f.code} {f.ref or ''} {f.message}"
        for f in checked.flags
        if f.code not in INFORMATIONAL
    ]
    # The validator turns an update it cannot apply into a question, also without a flag; in a
    # written case that is a mistake (a quote not said, a wrong target), never the intent.
    left = {i.ref for i in checked.proposal.items}
    problems += [
        f"{i.ref}: the validator removed this {i.action} item and asked instead"
        for i in shown.items
        if i.ref not in left
    ]
    # Decision rule 7: "today" alone sets no field. A field holding it is nearly always a label
    # off by one, because "today" said in passing ("today was a mess") takes T1.
    today = {h.value for h in hints.dates if h.text.lower() == "today"}
    from_today = today | {f"{v}T09:00" for v in today}  # with the reminder default added
    problems += [
        f"{i.ref}: {field} comes from \"today\" said alone (rule 7); is the T label off by one?"
        for i in checked.proposal.items
        for field in ("due", "remind_at", "starts_at", "follow_up_at", "defer_until")
        if getattr(i, field) in from_today
    ]
    # The validator drops a context the rules module did not offer, without a flag; a written
    # context that disappears is the author's mistake.
    kept = {i.ref: i.context for i in checked.proposal.items}
    problems += [
        f"{i.ref}: context={i.context} is not offered by the rules (no trigger word)"
        for i in shown.items
        if i.context and kept.get(i.ref) != i.context
    ]
    full = {
        "id": case_id,
        "case_type": case["k"],
        "tree": tree,
        "now": now_text,
        "tz": tz,
        "input": case["in"],
        "rules_hints": to_dict(hints),
        "expected": to_dict(checked.proposal),
    }
    if answers is not None:
        first_hints = DefaultRules().hints(case["in"], engine.known_names(), engine.contexts(),
                                           now, tz)  # fmt: skip
        try:
            previous = decode(compact.parse(case["previous"].strip() + "\nend"),
                              _identity_labels(engine, first_hints))  # fmt: skip
        except Exception as error:  # noqa: BLE001
            return {}, [f"cannot read previous: {error}"]
        full["previous"] = to_dict(previous)
        full["answers"] = answers
    if case.get("note"):
        full["scoring_note"] = case["note"]
    problems += check_case(full)
    return full, problems


def _identity_labels(engine: Engine, hints) -> Labels:
    nodes = {n.id: n for n in engine.tree() if n.id != INBOX_ID}
    nodes[INBOX_LABEL] = engine.get_node(INBOX_ID)
    return Labels(
        nodes=nodes,
        people={p.id: p for p in engine.people()},
        dates={f"T{i}": d for i, d in enumerate(hints.dates, 1)},
        repeats={f"R{i}": r for i, r in enumerate(hints.repeats, 1)},
    )


def expand_file(path: Path) -> tuple[list[dict], list[str]]:
    source = yaml.safe_load(path.read_text())
    out, problems = [], []
    for n, case in enumerate(source["cases"], 1):
        case_id = f"{path.stem}-{n:03d}"
        full, found = expand(case, source["tree"], source["now"], case_id)
        if found:
            problems += [f"{case_id} ({case.get('in', '')[:50]}): {p}" for p in found]
        else:
            out.append(full)
    return out, problems


def main(src: str, dest: str) -> int:
    Path(dest).mkdir(parents=True, exist_ok=True)
    total, bad = 0, 0
    paths = [Path(src)] if Path(src).is_file() else sorted(Path(src).glob("*.yaml"))
    for path in paths:
        cases, problems = expand_file(path)
        total += len(cases) + len({p.split(" ")[0] for p in problems})
        bad += len({p.split(" ")[0] for p in problems})
        for problem in problems:
            print(problem)
        lines = [json.dumps(c, ensure_ascii=False) for c in cases]
        (Path(dest) / f"{path.stem}.jsonl").write_text("\n".join(lines) + "\n" if lines else "")
    print(f"{total} cases, {bad} with problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))

