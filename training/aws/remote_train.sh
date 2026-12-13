#!/usr/bin/env bash
# Runs ON the GPU instance, inside the folder run_on_aws.sh copied there.
#
#   RUN=full EXTRA="" training/aws/remote_train.sh smollm3-3b granite-4.2-3b
#
# Trains each model, exports it to GGUF and keeps only what is worth copying back: the
# adapter, run.json and the .gguf file. Writes runs/DONE at the end, or runs/FAILED.
# A fail-safe shuts the machine down after MAX_MINUTES whatever happens, so a forgotten or
# stuck run does not keep billing. The instance's shutdown behaviour should be "stop".
set -euo pipefail
trap 'touch runs/FAILED' ERR
mkdir -p runs
rm -f runs/DONE runs/FAILED
sudo shutdown -h "+${MAX_MINUTES:-360}"

if ! command -v uv >/dev/null; then
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$PATH"
fi
uv venv -q --allow-existing --python 3.12 .venv-train
uv pip install -q --python .venv-train/bin/python -r training/requirements.txt
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader

RUN=${RUN:-full}
for model in "$@"; do
  out="runs/${model}_${RUN}"
  # shellcheck disable=SC2086  # EXTRA holds several arguments
  .venv-train/bin/python -m training.finetune_lora --model "$model" --out "$out" ${EXTRA:-}
  training/export_gguf.sh "$out/merged" "runs/gguf/${model}_${RUN}.gguf"
  rm -rf "$out/merged" "$out/checkpoints"
done
touch runs/DONE
