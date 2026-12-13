"""Fine-tune one base model with LoRA on the training examples (M4). Runs on a GPU machine.

    python -m training.finetune_lora --model smollm3-3b --examples data/train/examples.jsonl \
        --out runs/smollm3-3b_full

Loss is taken on the answer only: each example is a prompt rendered exactly as the placer
renders it at run time (training/chat_render.py) and a completion that is the compact answer
and the end-of-turn token. One example in ten, chosen by case id, is held out to watch the
validation loss; the cases' real test is `make eval` on the development set afterwards.

`--fraction 0.25` trains on a quarter of the training examples, for the learning curve in
docs/SPEC.md: if a half does as well as all, more data will not help much.

What it writes to --out: the LoRA adapter, the merged model in bf16 (for training/export_gguf.sh),
the validation losses and run.json with every setting, so a run can be repeated.

Needs training/requirements.txt, not the project's own dependencies. Settings follow the TRL
1.20 and PEFT 0.22 documentation (checked 2026-12-13).
"""

import argparse
import hashlib
import json
import random
import time
from pathlib import Path

from training.base_models import BASE_MODELS
from training.chat_render import end_of_turn, render


def held_out(case_id: str, share: int = 10) -> bool:
    """One case in `share`, the same ones on every run and for every model."""
    return int(hashlib.sha256(case_id.encode()).hexdigest(), 16) % share == 0


def split(examples: list[dict], fraction: float, seed: int) -> tuple[list[dict], list[dict]]:
    """(training examples, held-out examples). `fraction` thins only the training part."""
    train = [e for e in examples if not held_out(e["id"])]
    valid = [e for e in examples if held_out(e["id"])]
    if fraction < 1:
        random.Random(seed).shuffle(train)
        train = sorted(train[: round(len(train) * fraction)], key=lambda e: e["id"])
    return train, valid


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("--model", required=True, choices=sorted(BASE_MODELS))
    p.add_argument("--examples", default="data/train/examples.jsonl")
    p.add_argument("--out", required=True)
    p.add_argument("--fraction", type=float, default=1.0)
    p.add_argument("--epochs", type=float, default=3)
    p.add_argument("--lr", type=float, default=2e-4)
    p.add_argument("--rank", type=int, default=16)
    p.add_argument("--batch", type=int, default=4, help="examples per GPU step")
    p.add_argument("--accumulate", type=int, default=2, help="steps per optimizer update")
    p.add_argument("--max-length", type=int, default=4096, help="tokens; longer examples fail")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--dry-run", action="store_true",
                   help="render and count tokens with the tokenizer only; no GPU or weights")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    from transformers import AutoTokenizer  # heavy imports only when run

    base = BASE_MODELS[args.model]
    tokenizer = AutoTokenizer.from_pretrained(base.repo, revision=base.revision)
    end = end_of_turn(tokenizer.apply_chat_template)
    if end not in tokenizer.get_vocab():
        raise SystemExit(f"end-of-turn marker {end!r} is not one token of {base.repo}")
    examples = [json.loads(line) for line in Path(args.examples).read_text().splitlines() if line]
    train, valid = split(examples, args.fraction, args.seed)
    rows = {
        name: [render(e["messages"], tokenizer.apply_chat_template, end) for e in part]
        for name, part in (("train", train), ("valid", valid))
    }
    lengths = [len(tokenizer(r["prompt"] + r["completion"], add_special_tokens=False).input_ids)
               for r in rows["train"] + rows["valid"]]  # fmt: skip
    print(f"{len(train)} training and {len(valid)} held-out examples; tokens per example: "
          f"median {sorted(lengths)[len(lengths) // 2]}, max {max(lengths)}")  # fmt: skip
    if max(lengths) > args.max_length:
        raise SystemExit(f"an example has {max(lengths)} tokens, over --max-length")
    if args.dry_run:
        print("--- first prompt ---\n" + rows["train"][0]["prompt"])
        print("--- first completion ---\n" + rows["train"][0]["completion"])
        return 0
    return train_and_save(args, base, tokenizer, end, rows)


def train_and_save(args, base, tokenizer, end: str, rows: dict[str, list[dict]]) -> int:
    import torch
    from datasets import Dataset
    from peft import LoraConfig
    from transformers import AutoModelForCausalLM
    from trl import SFTConfig, SFTTrainer

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    model = AutoModelForCausalLM.from_pretrained(
        base.repo, revision=base.revision, dtype=torch.bfloat16
    )
    config = SFTConfig(
        output_dir=str(out / "checkpoints"),
        num_train_epochs=args.epochs,
        learning_rate=args.lr,
        lr_scheduler_type="cosine",
        warmup_steps=0.05,  # under 1: a share of all steps (Transformers 5)
        per_device_train_batch_size=args.batch,
        per_device_eval_batch_size=args.batch,
        gradient_accumulation_steps=args.accumulate,
        gradient_checkpointing=True,
        bf16=True,
        max_length=args.max_length,
        completion_only_loss=True,
        eos_token=end,
        eval_strategy="epoch",
        save_strategy="epoch",
        save_total_limit=2,
        logging_steps=10,
        report_to="none",
        seed=args.seed,
    )
    lora = LoraConfig(
        r=args.rank,
        lora_alpha=2 * args.rank,
        lora_dropout=0.05,
        target_modules="all-linear",
        task_type="CAUSAL_LM",
    )
    trainer = SFTTrainer(
        model=model,
        args=config,
        train_dataset=Dataset.from_list(rows["train"]),
        eval_dataset=Dataset.from_list(rows["valid"]),
        processing_class=tokenizer,
        peft_config=lora,
    )
    started = time.time()
    resume = any((out / "checkpoints").glob("checkpoint-*"))  # a spot instance may be stopped
    trainer.train(resume_from_checkpoint=resume or None)
    minutes = (time.time() - started) / 60
    trainer.model.save_pretrained(out / "adapter")
    merged = trainer.model.merge_and_unload()
    merged.save_pretrained(out / "merged", safe_serialization=True)
    tokenizer.save_pretrained(out / "merged")
    losses = [h for h in trainer.state.log_history if "eval_loss" in h]
    (out / "run.json").write_text(json.dumps({
        "base": {"name": base.name, "repo": base.repo, "revision": base.revision},
        "settings": vars(args), "end_of_turn": end,
        "train_examples": len(rows["train"]), "held_out_examples": len(rows["valid"]),
        "minutes": round(minutes, 1), "eval_losses": losses,
    }, indent=2))  # fmt: skip
    print(f"done in {minutes:.0f} min; held-out loss by epoch: "
          + ", ".join(f"{h['eval_loss']:.3f}" for h in losses))  # fmt: skip
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
