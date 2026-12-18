#!/usr/bin/env bash
# Merged fine-tuned model -> GGUF, 4-bit (Q4_K_M), the format the placer and the phone run.
#
#   training/export_gguf.sh runs/smollm3-3b_full/merged models/llm/tuned/smollm3-3b_full.gguf
#
# Uses llama.cpp's own converter and quantizer, pinned to release v1.1.1 (checked 2026-12-13:
# its converter knows GraniteForCausalLM, SmolLM3ForCausalLM and Qwen3ForCausalLM). Needs git,
# cmake, a C++ compiler and uv (used to build the converter's own environment).
set -euo pipefail

MERGED=${1:?merged model folder}
OUT=${2:?output .gguf path}
LLAMA_TAG=v1.1.1
LLAMA_DIR=${LLAMA_DIR:-$HOME/llama.cpp}

if [ ! -d "$LLAMA_DIR" ]; then
  git clone --depth 1 --branch "$LLAMA_TAG" https://github.com/ggml-org/llama.cpp "$LLAMA_DIR"
fi
if [ ! -x "$LLAMA_DIR/build/bin/llama-quantize" ]; then
  cmake -S "$LLAMA_DIR" -B "$LLAMA_DIR/build" -DGGML_CUDA=OFF -DLLAMA_CURL=OFF >/dev/null
  cmake --build "$LLAMA_DIR/build" --target llama-quantize -j "$(nproc)" >/dev/null
fi
# The converter pins its own versions (an older transformers and a CPU torch), so it gets its
# own environment instead of sharing the training one. Build it with uv: the GPU AMIs ship a
# system python3 without the venv/ensurepip module, so `python3 -m venv` fails there.
if [ ! -x "$LLAMA_DIR/.venv/bin/python" ]; then
  command -v uv >/dev/null || export PATH="$HOME/.local/bin:$PATH"
  uv venv -q --python 3.12 "$LLAMA_DIR/.venv"
  uv pip install -q --python "$LLAMA_DIR/.venv/bin/python" \
    -r "$LLAMA_DIR/requirements/requirements-convert_hf_to_gguf.txt"
fi

# LoRA leaves the tokenizer unchanged, but the trainer re-saves it with transformers 5.x in a
# format (tokenizer_class "TokenizersBackend") that the converter's older transformers cannot
# read. Replace the merged tokenizer with the base model's own files, named in run.json beside
# the merge, so the converter reads a tokenizer it understands.
RUN_JSON="$(dirname "$MERGED")/run.json"
if [ -f "$RUN_JSON" ]; then
  "$LLAMA_DIR/.venv/bin/python" - "$MERGED" "$RUN_JSON" <<'PY'
import json, shutil, sys
from pathlib import Path
from huggingface_hub import hf_hub_download
merged, base = Path(sys.argv[1]), json.load(open(sys.argv[2]))["base"]
for name in ("tokenizer.json", "tokenizer_config.json", "special_tokens_map.json",
             "tokenizer.model", "vocab.json", "merges.txt", "added_tokens.json"):
    try:
        shutil.copy2(hf_hub_download(base["repo"], name, revision=base["revision"]), merged / name)
    except Exception:
        pass
PY
fi

mkdir -p "$(dirname "$OUT")"
F16="${OUT%.gguf}.f16.gguf"
"$LLAMA_DIR/.venv/bin/python" "$LLAMA_DIR/convert_hf_to_gguf.py" "$MERGED" --outtype f16 --outfile "$F16"
"$LLAMA_DIR/build/bin/llama-quantize" "$F16" "$OUT" Q4_K_M
rm -f "$F16"
ls -l "$OUT"
