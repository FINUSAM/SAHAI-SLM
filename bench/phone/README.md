# Phone benchmark (M2)

The spec drops any model that is too slow for the phone. This kit measures each candidate on a
real mid-range Android phone with prompts of the real length: load time, the time to answer one
request, and peak memory. It needs about 7 GB free on the phone for all three models, and about
an hour. Nothing leaves the phone.

## What it measures

| Step | What | Why |
| --- | --- | --- |
| Load | Time to read the model and make one token, and peak memory | Cold start of the capture screen |
| Cold request | The whole prompt (fixed instructions and examples plus one long request) and a long answer | The first capture after the app starts |
| Warm request | Only the request and the answer; the fixed part is already cached | Every capture after the first |

The token counts in `sizes.env` come from the laptop eval: the fixed part's length for each
model, and the 95th-percentile request and answer lengths over the development cases. Regenerate
them with `make bench-sizes` after the prompt changes.

## Steps

1. Install Termux from F-Droid or GitHub (the Play Store build is experimental), then:

       pkg update && pkg install git cmake clang time
       git clone https://github.com/ggml-org/llama.cpp && cd llama.cpp
       cmake -B build -DCMAKE_BUILD_TYPE=Release && cmake --build build -j4 --target llama-bench

   These steps follow llama.cpp's `docs/android.md` and `docs/build.md`.
2. Copy the three `.gguf` files from `models/llm/` on the laptop to a folder on the phone, for
   example `~/models` (`termux-setup-storage` gives Termux access to the Downloads folder).
3. Copy this folder (`bench/phone/`) to the phone, then from the `llama.cpp` folder run:

       bash ~/phone/run_bench.sh ~/models

   Set `THREADS=6` (or another count) in front to try more cores. Keep the phone plugged in,
   screen on, and nothing else running.
4. Send back the files in `llama.cpp/sahai_bench/`. Put them in `bench/phone/results/` on the
   laptop; `make bench-report` then prints the speed table for `docs/m2_results.md`.

## The bar a model must pass

`docs/SPEC.md` gives no number. Proposed here, for the owner's OK: a warm request finishes in
under 10 seconds, and peak memory stays under 2.5 GB on a phone with 8 GB, so the app and the
OS keep room. A model over either limit is dropped.
