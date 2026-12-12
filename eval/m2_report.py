"""Turns the M2 eval runs into tables: scores by case type and by check, and speed.

    python -m eval.m2_report results/m2/*.json > docs/m2_tables.md

Each input file is written by `make eval-model` (eval/run_eval.py --json).
"""

import json
import statistics
import sys
from pathlib import Path

from eval.case_types import CASE_TYPES
from eval.score import CHECKS


def load(paths: list[str]) -> list[dict]:
    runs = [json.loads(Path(p).read_text()) for p in paths]
    return sorted(runs, key=lambda r: (r["model"] or "", r.get("format") or "json", r["passes"]))


def name(run: dict) -> str:
    compact = ", compact" if run.get("format") == "compact" else ""
    return f"{run['model']}, {run['passes']} pass{'es' if run['passes'] > 1 else ''}{compact}"


def tables(runs: list[dict]) -> str:
    out = []
    heads = [name(r) for r in runs]
    out.append("| Case type | Cases | " + " | ".join(heads) + " |")
    out.append("| --- | --- |" + " --- |" * len(runs))
    for case_type in CASE_TYPES:
        counts = []
        for run in runs:
            group = [r for r in run["rows"] if r["case_type"] == case_type.slug]
            counts.append(f"{sum(r['passed'] for r in group)}")
        total = len([r for r in runs[0]["rows"] if r["case_type"] == case_type.slug])
        if total:
            out.append(f"| {case_type.label} | {total} | " + " | ".join(counts) + " |")
    out.append(f"| **All** | {len(runs[0]['rows'])} | "
               + " | ".join(f"**{sum(r['passed'] for r in run['rows'])}**" for run in runs)
               + " |")  # fmt: skip
    out.append("")
    out.append("| Check (share of cases right) | " + " | ".join(heads) + " |")
    out.append("| --- |" + " --- |" * len(runs))
    for check in CHECKS:
        rates = [sum(r["checks"][check] for r in run["rows"]) / len(run["rows"]) for run in runs]
        out.append(f"| {check} | " + " | ".join(f"{x:.0%}" for x in rates) + " |")
    out.append("")
    out.append("| Speed on this machine (4 CPU cores) | " + " | ".join(heads) + " |")
    out.append("| --- |" + " --- |" * len(runs))
    for label, fn in (
        ("Median seconds per case", lambda s: statistics.median(x["seconds"] for x in s)),
        ("95th percentile seconds", lambda s: _p95([x["seconds"] for x in s])),
        ("Median answer tokens", lambda s: statistics.median(x["output_tokens"] for x in s)),
        ("Cases that needed the retry", lambda s: sum(x["attempts"] > 1 for x in s)),
        ("Cases sent to the Inbox (model failed twice)", lambda s: sum(x["fell_back"] for x in s)),
    ):
        values = []
        for run in runs:
            stats = [r["stats"] for r in run["rows"] if r.get("stats")]
            value = fn(stats) if stats else "-"
            values.append(f"{value:.0f}" if isinstance(value, float) else str(value))
        out.append(f"| {label} | " + " | ".join(values) + " |")
    return "\n".join(out) + "\n"


def _p95(values: list[float]) -> float:
    ordered = sorted(values)
    return ordered[max(0, int(0.95 * len(ordered) + 0.999) - 1)]


if __name__ == "__main__":
    print(tables(load(sys.argv[1:])))
