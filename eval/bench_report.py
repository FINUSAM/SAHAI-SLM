"""Turns the phone benchmark's result files into the speed table for docs/m2_results.md.

    python -m eval.bench_report bench/phone/results/   (make bench-report)

The folder holds what `bench/phone/run_bench.sh` wrote on the phone: `device.txt` and one
`<model>.txt` per model. Each holds llama-bench's markdown tables and the peak memory that
`time` measured. Speeds (tokens a second) become seconds with the token counts in
`bench/phone/sizes.env`, the same counts the phone run used.
"""

import re
import sys
from dataclasses import dataclass
from pathlib import Path

SIZES = Path("bench/phone/sizes.env")

# The bar a model must pass (bench/phone/README.md). Proposed, waiting for the owner's OK.
WARM_LIMIT_SECONDS = 10.0
PEAK_LIMIT_GB = 2.5

# Pass one of two: the split instructions and the message, then the parts.
SPLIT_REQUEST_TOKENS = 130
SPLIT_OUTPUT_TOKENS = 30


@dataclass
class Speeds:
    load_seconds: float | None
    peak_gb: float | None
    prompt: float | None  # prompt tokens a second, from an empty cache
    output: float | None  # answer tokens a second, from an empty cache (not used: optimistic)
    warm_prompt: float | None  # prompt tokens a second after the cached fixed part
    warm_output: float | None  # answer tokens a second after the cached fixed part


def read_sizes(path: Path = SIZES) -> dict[str, dict[str, int]]:
    """{model: {"prefix": n, "request": n, "output": n}} from sizes.env."""
    values = dict(line.split("=", 1) for line in path.read_text().splitlines() if "=" in line)
    sizes: dict[str, dict[str, int]] = {}
    for name in values["MODELS"].strip('"').split():
        key = re.sub(r"[-.]", "_", name)
        sizes[name] = {
            part: int(values[f"{part.upper()}_{key}"]) for part in ("prefix", "request", "output")
        }
    return sizes


def parse_log(text: str) -> Speeds:
    """The numbers in one model's result file."""
    rates: dict[str, float] = {}
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 3:
            continue
        test, rate = cells[-2], cells[-1]
        match = re.fullmatch(r"(pp|tg)(\d+)( @ d\d+)?", test)
        number = re.match(r"[\d.]+", rate)
        if match and number and int(match.group(2)) > 1:  # tg1 is the load run
            kind = match.group(1) + ("_warm" if match.group(3) else "")
            rates.setdefault(kind, float(number.group()))
    load = re.search(r"load_and_one_token_seconds=([\d.]+)", text)
    peaks = [int(kb) for kb in re.findall(r"peak_rss_kb=(\d+)", text)]
    return Speeds(
        load_seconds=float(load.group(1)) if load else None,
        peak_gb=max(peaks) / 1024 / 1024 if peaks else None,
        prompt=rates.get("pp"),
        output=rates.get("tg"),
        warm_prompt=rates.get("pp_warm"),
        warm_output=rates.get("tg_warm"),
    )


def seconds(prompt_tokens: int, prompt_rate: float | None, output_tokens: int,
            output_rate: float | None) -> float | None:  # fmt: skip
    if not prompt_rate or not output_rate:
        return None
    return prompt_tokens / prompt_rate + output_tokens / output_rate


def report(folder: Path, sizes: dict[str, dict[str, int]]) -> str:
    device = (folder / "device.txt").read_text().strip() if (folder / "device.txt").exists() else ""
    lines = [f"Device: {' / '.join(device.splitlines())}", ""] if device else []
    lines += [
        "| Model | Load (s) | Peak memory (GB) | Cold request (s) | Warm request (s) "
        "| Warm, two passes (s) | Passes the bar |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for name, size in sizes.items():
        path = folder / f"{name}.txt"
        if not path.exists():
            lines.append(f"| {name} | not run | | | | | |")
            continue
        s = parse_log(path.read_text())
        # llama-bench times answer tokens from an empty context, which is faster than after a
        # 3,700-token prompt; the answer always comes after the prompt, so both requests use the
        # speed measured after the fixed part.
        cold = seconds(size["prefix"] + size["request"], s.prompt, size["output"], s.warm_output)
        warm = seconds(size["request"], s.warm_prompt, size["output"], s.warm_output)
        split = seconds(SPLIT_REQUEST_TOKENS, s.warm_prompt, SPLIT_OUTPUT_TOKENS, s.warm_output)
        two = warm + split if warm is not None and split is not None else None
        ok = (
            warm is not None and s.peak_gb is not None
            and warm < WARM_LIMIT_SECONDS and s.peak_gb < PEAK_LIMIT_GB
        )  # fmt: skip
        lines.append(
            f"| {name} | {_num(s.load_seconds)} | {_num(s.peak_gb, 2)} | {_num(cold)} "
            f"| {_num(warm)} | {_num(two)} | {'yes' if ok else 'no'} |"
        )
    lines += [
        "",
        f"The bar: a warm one-pass request under {WARM_LIMIT_SECONDS:g} s and peak memory under "
        f"{PEAK_LIMIT_GB:g} GB. Two passes add the split call: about {SPLIT_REQUEST_TOKENS} "
        f"request tokens and {SPLIT_OUTPUT_TOKENS} answer tokens after the same cached part.",
    ]
    return "\n".join(lines)


def _num(value: float | None, digits: int = 1) -> str:
    return "?" if value is None else f"{value:.{digits}f}"


if __name__ == "__main__":
    print(report(Path(sys.argv[1] if len(sys.argv) > 1 else "bench/phone/results"), read_sizes()))
