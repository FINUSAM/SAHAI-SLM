from eval.bench_report import parse_log, read_sizes, report

LOG = """== granite-4.2-3b  prefix=3250 request=532 output=183
| model                          |       size |     params | backend    | threads |            test |                  t/s |
| ------------------------------ | ---------: | ---------: | ---------- | ------: | --------------: | -------------------: |
| granitehybrid 3B Q4_K - Medium |   2.09 GiB |     3.41 B | CPU        |       4 |             tg1 |          9.10 ± 0.00 |
load_and_one_token_seconds=3.20 peak_rss_kb=2200000
| granitehybrid 3B Q4_K - Medium |   2.09 GiB |     3.41 B | CPU        |       4 |          pp3782 |         40.00 ± 0.50 |
| granitehybrid 3B Q4_K - Medium |   2.09 GiB |     3.41 B | CPU        |       4 |           tg183 |          8.00 ± 0.10 |
cold_peak_rss_kb=2400000
| granitehybrid 3B Q4_K - Medium |   2.09 GiB |     3.41 B | CPU        |       4 |   pp532 @ d3250 |         38.00 ± 0.20 |
| granitehybrid 3B Q4_K - Medium |   2.09 GiB |     3.41 B | CPU        |       4 |   tg183 @ d3250 |          7.50 ± 0.10 |
done granite-4.2-3b
"""


def test_the_log_gives_load_memory_and_both_speeds():
    s = parse_log(LOG)
    assert s.load_seconds == 3.2 and round(s.peak_gb, 2) == 2.29
    assert (s.prompt, s.output, s.warm_prompt, s.warm_output) == (40.0, 8.0, 38.0, 7.5)


def test_the_report_turns_speeds_into_seconds_and_a_verdict(tmp_path):
    (tmp_path / "granite-4.2-3b.txt").write_text(LOG)
    sizes = {"granite-4.2-3b": {"prefix": 3250, "request": 532, "output": 183},
             "qwen3-1.7b": {"prefix": 3167, "request": 533, "output": 356}}  # fmt: skip
    table = report(tmp_path, sizes)
    row = next(line for line in table.splitlines() if line.startswith("| granite"))
    # warm: 532/38 + 183/7.5 = 38.4 s, over the 10 s bar
    assert "| 38.4 |" in row and row.endswith("| no |")
    assert "| qwen3-1.7b | not run |" in table


def test_the_sizes_file_is_read_per_model():
    sizes = read_sizes()
    assert set(sizes) == {"granite-4.2-3b", "qwen3-1.7b", "smollm3-3b"}
    assert all(v > 0 for size in sizes.values() for v in size.values())
