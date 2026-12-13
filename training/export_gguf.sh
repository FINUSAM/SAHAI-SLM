#!/usr/bin/env bash
# Merged fine-tuned model -> GGUF, 4-bit (Q4_K_M), the format the placer and the phone run.
#
#   training/export_gguf.sh runs/smollm3-3b_full/merged models/llm/tuned/smollm3-3b_full.gguf
#
# Uses llama.cpp's own converter and quantizer, pinned to release v1.1.1 (checked 2026-12-13:
# its converter knows GraniteForCausalLM, SmolLM3ForCausalLM and Qwen3ForCausalLM). Needs git,
# cmake, a C++ compiler and Python 3 with venv; the converter gets its own environment.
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
# own environment instead of sharing the training one.
if [ ! -x "$LLAMA_DIR/.venv/bin/python" ]; then
  python3 -m venv "$LLAMA_DIR/.venv"
  "$LLAMA_DIR/.venv/bin/pip" install --quiet -r "$LLAMA_DIR/requirements/requirements-convert_hf_to_gguf.txt"
fi

mkdir -p "$(dirname "$OUT")"
F16="${OUT%.gguf}.f16.gguf"
"$LLAMA_DIR/.venv/bin/python" "$LLAMA_DIR/convert_hf_to_gguf.py" "$MERGED" --outtype f16 --outfile "$F16"
"$LLAMA_DIR/build/bin/llama-quantize" "$F16" "$OUT" Q4_K_M
rm -f "$F16"
ls -l "$OUT"
