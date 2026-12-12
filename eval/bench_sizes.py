"""Writes bench/phone/sizes.env: the prompt and answer lengths the phone benchmark must use.

    python -m eval.bench_sizes results/m2/qwen3-1.7b_1pass.json [more result files]

For each model: the length of the fixed part (instructions and worked examples, in the model's
own chat template), and the 95th-percentile request and answer lengths over the cases in that
model's eval results. All in the model's own tokens. Give one result file per model: the one
whose answer format will be measured.
"""

import json
import math
import sys
from pathlib import Path

from core.pipeline import language_model_file, language_model_prefix_tokens

OUT = Path("bench/phone/sizes.env")


def p95(values: list[int]) -> int:
    ordered = sorted(values)
    return ordered[max(0, math.ceil(0.95 * len(ordered)) - 1)]


def main(paths: list[str]) -> None:
    lines, names = [], []
    for path in paths:
        run = json.loads(Path(path).read_text())
        name = run["model"]
        if name in names:
            continue
        names.append(name)
        prefix = language_model_prefix_tokens(name, run.get("format") or "json")
        stats = [r["stats"] for r in run["rows"] if r.get("stats")]
        request = p95([s["prompt_tokens"] // s["attempts"] - prefix for s in stats])
        output = p95([s["output_tokens"] // s["attempts"] for s in stats])
        key = name.replace("-", "_").replace(".", "_")
        lines += [f"FILE_{key}={language_model_file(name)}", f"PREFIX_{key}={prefix}",
                  f"REQUEST_{key}={request}", f"OUTPUT_{key}={output}"]  # fmt: skip
    OUT.write_text(f'MODELS="{" ".join(names)}"\n' + "\n".join(lines) + "\n")
    print(OUT.read_text())


if __name__ == "__main__":
    main(sys.argv[1:])
