"""Training cases -> chat examples for fine-tuning (M4).

Each case becomes one conversation: the short tuned system text, the request exactly as the
placer writes it at run time, and the expected answer in the compact format. The request is
built the way `modules/placer/llamacpp.py` builds it: real rules hints, real retrieval on the
case's tree, labels shuffled with the message as seed.

Retrieval can miss an item the answer needs. That item is then added to the candidates, so the
example stays correct; the count is reported, because many misses mean the cases do not look
like what retrieval will see.

    python -m training.build_examples data/train/cases data/train/examples.jsonl
"""

import json
import sys
from datetime import datetime
from pathlib import Path

from core.config import ModuleChoice, load_config, with_choices
from core.pipeline import Engine, build_engine
from core.text import said
from core.types import Hints, Hit, Proposal, from_dict, to_dict
from eval.cases import load_cases, tree_path
from eval.retrieval_eval import needed_ids
from modules.placer import compact
from modules.placer.codec import decode, encode
from modules.placer.labels import make_labels
from modules.placer.prompt import answer_text, request_text, tuned_instructions

FORMAT = "compact"


def engine_for(tree: str, engines: dict[str, Engine]) -> Engine:
    if tree not in engines:
        config = with_choices(load_config(), store=ModuleChoice("sqlite"))
        config.db_path, config.seed_tree = ":memory:", str(tree_path(tree))
        engines[tree] = build_engine(config)
    return engines[tree]


def build(case: dict, engine: Engine) -> tuple[dict, list[str]]:
    """One case -> (chat example, IDs that retrieval missed and were added)."""
    hints = from_dict(Hints, case["rules_hints"])
    now = datetime.fromisoformat(case["now"])
    answers = case.get("answers")
    text = case["input"]
    candidates = engine.retriever.candidates(said(text, answers), hints, now)
    offered = {h.node.id for h in candidates.nodes} | {p.id for p in candidates.people}
    added = sorted(needed_ids(case) - offered)
    people = {p.id: p for p in engine.people()}
    for node_id in added:
        if node_id in people:
            candidates.people.append(people[node_id])
        else:
            candidates.nodes.append(Hit(node=engine.get_node(node_id), score=0.0, source="added"))
    labels = make_labels(candidates, hints, seed=text)
    expected = from_dict(Proposal, case["expected"])
    answer = answer_text(encode(expected, labels), FORMAT)
    before = None
    if case.get("previous"):
        before = answer_text(encode(from_dict(Proposal, case["previous"]), labels), FORMAT)
    request = request_text(text, labels, hints, now, case["tz"], before, answers)
    # The answer must give the expected proposal back once the validator has done its part
    # (the 09:00 default, the bucket), as it does at run time.
    shown = decode(compact.parse(answer), labels)
    back = engine.validator.check(shown, said(text, answers), hints, candidates, now, case["tz"])
    if to_dict(back.proposal) != to_dict(expected):
        raise ValueError(f"{case['id']}: the answer does not read back as the expected proposal")
    example = {
        "id": case["id"],
        "case_type": case["case_type"],
        "messages": [
            {"role": "system", "content": tuned_instructions()},
            {"role": "user", "content": request},
            {"role": "assistant", "content": answer},
        ],
    }
    return example, added


def main(src: str, dest: str) -> int:
    engines: dict[str, Engine] = {}
    examples, missed = [], 0
    for case in load_cases(src):
        example, added = build(case, engine_for(case["tree"], engines))
        examples.append(example)
        if added:
            missed += 1
            print(f"{case['id']}: retrieval missed {', '.join(added)}; added")
    Path(dest).write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in examples))
    print(f"{len(examples)} examples written to {dest}; retrieval missed something in {missed}")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
