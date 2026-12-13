#!/usr/bin/env bash
# Runs on the LAPTOP (Linux, macOS, or Git Bash on Windows: it needs only ssh and tar).
# Copies the training code and examples to a GPU instance you started, trains there, copies
# the results back and stops the instance.
#
#   SSH_KEY=~/.ssh/sahai.pem training/aws/run_on_aws.sh HOST INSTANCE_ID smollm3-3b ...
#   RUN=half EXTRA="--fraction 0.5" training/aws/run_on_aws.sh HOST INSTANCE_ID smollm3-3b
#
# Only the training code and data/train/examples.jsonl leave the laptop: invented examples,
# never real user text. Results land in runs/ (adapters, run.json) and models/llm/tuned/.
# Stopping needs the AWS command line signed in; without it, stop the instance yourself.
set -euo pipefail
HOST=${1:?instance public DNS name or IP}
INSTANCE=${2:?instance id, i-...}
shift 2
[ $# -gt 0 ] || { echo "name at least one model" >&2; exit 2; }
SSH=(ssh -i "${SSH_KEY:?set SSH_KEY to the instance key file}" -o StrictHostKeyChecking=accept-new)
TARGET="${REMOTE_USER:-ubuntu}@$HOST"
DIR=sahai-train

tar czf - --exclude '__pycache__' training data/train/examples.jsonl \
  | "${SSH[@]}" "$TARGET" "mkdir -p $DIR && tar xzf - -C $DIR"
"${SSH[@]}" "$TARGET" "cd $DIR && RUN='${RUN:-full}' EXTRA='${EXTRA:-}' MAX_MINUTES='${MAX_MINUTES:-360}' \
  nohup training/aws/remote_train.sh $* > train.log 2>&1 < /dev/null &"

echo "training started; checking every 5 minutes (Ctrl-C stops the watching, not the run)"
until "${SSH[@]}" "$TARGET" "test -e $DIR/runs/DONE -o -e $DIR/runs/FAILED"; do
  sleep 300
  "${SSH[@]}" "$TARGET" "tail -n 2 $DIR/train.log" || true
done

mkdir -p runs models/llm/tuned
"${SSH[@]}" "$TARGET" "cd $DIR && tar czf - --exclude gguf runs train.log" | tar xzf - \
  --exclude runs/DONE --exclude runs/FAILED
mv train.log "runs/train_${RUN:-full}.log"
"${SSH[@]}" "$TARGET" "cd $DIR/runs && tar cf - gguf 2>/dev/null" | tar xf - -C models/llm/tuned \
  --strip-components=1 || true
if "${SSH[@]}" "$TARGET" "test -e $DIR/runs/FAILED"; then
  echo "the run FAILED; see runs/train_${RUN:-full}.log" >&2
fi

if command -v aws >/dev/null; then
  aws ec2 stop-instances --instance-ids "$INSTANCE" --output text
else
  echo "STOP THE INSTANCE NOW in the EC2 console: $INSTANCE (the fail-safe stops it later)" >&2
fi
