# M4: training on AWS

How the fine-tune runs, step by step. Only invented training examples and public base models
go to AWS; real user text never leaves the laptop.

## What is where

| Piece | File |
| --- | --- |
| Invented users (training trees) | `data/train/trees/*.txt` → `data/seed_trees/train_*.json` |
| Written training cases | `data/train/src/*.yaml` → `data/train/cases/*.jsonl` (`make train-cases`) |
| Chat examples with real retrieval | `data/train/examples.jsonl` (`make train-examples`) |
| Base models, pinned | `training/base_models.py` |
| Fine-tune (LoRA, loss on the answer only) | `training/finetune_lora.py` |
| LoRA → GGUF Q4_K_M | `training/export_gguf.sh` |
| Run on a GPU instance | `training/aws/run_on_aws.sh` (laptop) and `training/aws/remote_train.sh` (instance) |

## One-time setup

1. **GPU quota.** In the AWS console, open Service Quotas, then Amazon EC2, then "Running
   On-Demand G and VT instances". New accounts often have 0. Ask for 4 (vCPUs). Approval can
   take a day.
2. **Key pair.** EC2, Key pairs, create one (for example `sahai`), and save the `.pem` file on
   the laptop, for example `~/.ssh/sahai.pem` with `chmod 600`.
3. **AWS command line (optional).** With it, the run stops the instance by itself at the end.
   Sign in with `aws configure sso` in your own browser, or `aws configure` with a key typed
   into the terminal. Never paste a key into the chat.

### With the AWS command line

Run these in Git Bash (on Windows) or a terminal, with your region in place of `ap-south-1`.
The quota code and the image name are from memory, not checked against current AWS docs
(this session cannot reach them): if one fails, use the console instead.

```
# GPU quota: the value must be 4 or more
aws service-quotas get-service-quota --service-code ec2 --quota-code L-DB2E81BA --region ap-south-1
# ask for 4 if it is 0
aws service-quotas request-service-quota-increase --service-code ec2 --quota-code L-DB2E81BA \
  --desired-value 4 --region ap-south-1
# the newest Deep Learning Base image with the NVIDIA driver
aws ec2 describe-images --owners amazon --region ap-south-1 \
  --filters "Name=name,Values=Deep Learning Base OSS Nvidia Driver GPU AMI (Ubuntu 22.04)*" \
  --query 'sort_by(Images,&CreationDate)[-1].[ImageId,Name]' --output text
```

### On Windows

Run `training/aws/run_on_aws.sh` from **Git Bash** in the project folder: it needs only `ssh`
and `tar`, which Git Bash has. Keep the key file in your user folder (for example
`~/.ssh/sahai.pem`); if ssh refuses it as "too open", remove other users' access to the file in
its Properties, Security tab.

## Each training session

1. **Launch the instance** in the EC2 console:
   - Image: the AWS "Deep Learning Base OSS Nvidia Driver GPU AMI" for Ubuntu (it has the
     NVIDIA driver). Check the exact name in the console's AMI search; AWS renames these.
   - Type: `g6.xlarge` (L4, 24 GB), or `g5.xlarge` (A10G, 24 GB) where there is no g6.
   - Storage: 100 GB gp3 (base weights, the merged model and the converter).
   - Key pair: the one from setup. Network: allow SSH from your IP only.
   - Advanced, Shutdown behaviour: **Stop**.
2. **On the laptop**, from the project folder:

   ```
   make train-examples
   SSH_KEY=~/.ssh/sahai.pem training/aws/run_on_aws.sh <public DNS> <instance id> smollm3-3b
   ```

   It copies `training/` and `data/train/examples.jsonl`, trains, exports the GGUF, copies the
   adapter, `run.json` and the log into `runs/` and the GGUF into `models/llm/tuned/`, then
   stops the instance.
3. **If anything goes wrong**, stop the instance in the console. A fail-safe on the instance
   also shuts it down after 6 hours (`MAX_MINUTES`).
4. **Check** with `make eval` on the development cases (see below). Stopped instances still
   bill for their disk (100 GB is about $8 a month): terminate the instance when M4 is done.

## The runs M4 needs

| Run | Command | Why |
| --- | --- | --- |
| Pilot, all three models | `RUN=pilot EXTRA="--epochs 1" ... smollm3-3b granite-4.2-3b qwen3-1.7b` | Pick the base model |
| Learning curve | `RUN=q1 EXTRA="--fraction 0.25"`, `RUN=half EXTRA="--fraction 0.5"`, `RUN=full` | Does more data help? |
| Fix and retrain | `RUN=full2`, ... | After reading the failures |

Rough costs, all estimates until the first run measures them: a full run (3 epochs, about
1,000 examples of 600 tokens) on an L4 should take well under an hour, so about $1 per model
at about $0.8 an hour. Check the hourly price for your region in the console.

## Settings, and where they come from

- LoRA rank 16, alpha 32, dropout 0.05, on every linear layer; learning rate 2e-4, cosine,
  5% warm-up; 3 epochs; batch 4 × 2 steps; bf16. Common defaults for a small task, not tuned.
- Loss on the answer only. The prompt is rendered exactly as the placer renders it at run time:
  the model's own chat template, thinking off, the short tuned system text
  (`modules/placer/prompt_files/instructions_tuned.txt`), no worked examples.
- One example in ten, chosen by case id, is held out for the validation loss.
- TRL 1.20, PEFT 0.22, Transformers 5.27 and torch 2.15 (`training/requirements.txt`);
  llama.cpp release v1.1.1 for the GGUF. Checked on 2026-12-13.
- Base weights are downloaded on the instance only: 4 to 7 GB each, Apache-2.0, pinned in
  `training/base_models.py`.
