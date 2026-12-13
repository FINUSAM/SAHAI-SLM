"""The real placer: a small instruct model run by llama.cpp, with the answer forced by a grammar.

One pass: the whole message, all candidates, one answer. With two passes the pipeline first
calls `split`, retrieves candidates for each part, and then calls `propose` once with all of
them (see core/pipeline.py).

If the answer cannot be read twice in a row, the message goes to the Inbox as it is
(spec, validation rule 9). The second try samples with a little randomness, so it can differ.
"""

import json
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from core.fallback import inbox_fallback
from core.text import said
from core.types import Candidates, CaptureRecord, Hints, Proposal
from modules.placer import compact
from modules.placer.codec import DecodeError, decode, encode
from modules.placer.grammar import SPLIT_GRAMMAR, build_grammar
from modules.placer.known_models import KNOWN_LLMS, MODELS_DIR
from modules.placer.labels import make_labels
from modules.placer.prompt import (
    FORMATS,
    SPLIT_INSTRUCTIONS,
    answer_text,
    examples,
    instructions,
    request_text,
    tuned_instructions,
)


class ModelFileMissing(FileNotFoundError):
    """The GGUF file is not in models/llm. Run: make llm MODEL=<name>"""


@dataclass
class CallStats:
    """What the last model call cost, for the eval report."""

    prompt_tokens: int = 0
    output_tokens: int = 0
    seconds: float = 0.0
    attempts: int = 0
    fell_back: bool = False


class LlamaCppPlacer:
    def __init__(
        self,
        model: str,
        n_ctx: int = 8192,
        threads: int | None = None,
        max_tokens: int = 700,  # the longest expected answer is about 400 tokens
        retry_temperature: float = 0.4,
        models_dir: str = MODELS_DIR,
        format: str = "json",  # "compact": one short line per item (modules/placer/compact.py)
        tuned: str | None = None,  # a fine-tuned GGUF (M4), e.g. models/llm/tuned/x_full.gguf
    ):
        from llama_cpp import Llama  # imported here so tests without the library still run

        card = KNOWN_LLMS[model]
        path = Path(tuned) if tuned else Path(models_dir) / card.file
        if not path.exists():
            hint = "see docs/m4_training.md" if tuned else f"Run: make llm MODEL={model}"
            raise ModelFileMissing(f"{path} is missing. {hint}")
        if tuned and format != "compact":
            raise ValueError("a fine-tuned model answers in the compact format (format: compact)")
        self.version = f"{card.version}+{path.stem}" if tuned else card.version
        self.max_tokens = max_tokens
        self.retry_temperature = retry_temperature
        if format not in FORMATS:
            raise ValueError(f"unknown answer format {format!r}; known: {', '.join(FORMATS)}")
        self.format = format
        self.llm = Llama(model_path=str(path), n_ctx=n_ctx, n_threads=threads, seed=0,
                         verbose=False)  # fmt: skip
        self.template = _chat_template(self.llm)
        self.stats = CallStats()
        self._split_stats: CallStats | None = None
        if tuned:  # it learned the rules and the format in training: no long prompt
            self._prefix = [{"role": "system", "content": tuned_instructions()}]
        else:
            self._prefix = [{"role": "system", "content": instructions(format)}]
            for request, answer in examples(format):
                self._prefix += [{"role": "user", "content": request},
                                 {"role": "assistant", "content": answer}]  # fmt: skip

    def propose(
        self,
        text: str,
        hints: Hints,
        candidates: Candidates,
        now: datetime,
        tz: str,
        examples: list[CaptureRecord] = (),
        previous: Proposal | None = None,
        answers: dict[str, str] | None = None,
    ) -> Proposal:
        from llama_cpp import LlamaGrammar

        labels = make_labels(candidates, hints, seed=text)
        contexts = [c.context for c in hints.contexts]
        if self.format == "compact":
            rules = compact.build_grammar(labels, contexts, said(text, answers))
        else:
            rules = build_grammar(labels, contexts)
        grammar = LlamaGrammar.from_string(rules, verbose=False)
        before = answer_text(encode(previous, labels), self.format) if previous else None
        request = request_text(text, labels, hints, now, tz, before, answers)
        messages = [*self._prefix, {"role": "user", "content": request}]
        # After `split`, its call is counted with this one: together they are one capture.
        self.stats = self._split_stats or CallStats()
        self._split_stats = None
        for attempt in range(2):
            raw = self._complete(messages, grammar, 0.0 if attempt == 0 else self.retry_temperature)
            try:
                return decode(self._read(raw), labels)
            except (json.JSONDecodeError, compact.CompactError, DecodeError, KeyError,
                    IndexError, TypeError):  # fmt: skip
                continue
        self.stats.fell_back = True
        return inbox_fallback(text)

    def _read(self, answer: str) -> dict:
        """The model's answer in the raw form that codec.decode reads."""
        return compact.parse(answer) if self.format == "compact" else json.loads(answer)

    def split(self, text: str) -> list[str]:
        """Pass one of two: the message cut into the parts that need their own item."""
        from llama_cpp import LlamaGrammar

        grammar = LlamaGrammar.from_string(SPLIT_GRAMMAR, verbose=False)
        # The split request comes after the same fixed prefix as `propose`, so the prefix's
        # cached state is reused by both calls instead of being computed again for each.
        request = f"{SPLIT_INSTRUCTIONS}\n\nMessage: {text}"
        messages = [*self._prefix, {"role": "user", "content": request}]
        self.stats = CallStats()
        try:
            parts = json.loads(self._complete(messages, grammar, 0.0))["parts"]
        except (json.JSONDecodeError, KeyError):
            parts = []
        finally:
            self.stats.attempts = 0  # attempts and retries are counted for the proposal only
            self._split_stats = self.stats
        parts = [p.strip().strip('"').strip() for p in parts]  # models often quote each part
        return [p for p in parts if p] or [text]

    def _complete(self, messages: list[dict], grammar, temperature: float) -> str:
        started = time.perf_counter()
        # The prompt is rendered here, not by create_chat_completion, so thinking can be turned
        # off: a model that expects to think first (Qwen3, SmolLM3) does worse when the grammar
        # forbids it. Templates without the switch ignore it.
        rendered = self.template(messages=messages, enable_thinking=False)
        out = self.llm.create_completion(
            prompt=rendered.prompt, grammar=grammar, temperature=temperature,
            max_tokens=self.max_tokens, seed=0, stop=rendered.stop,
        )  # fmt: skip
        self.stats.seconds += time.perf_counter() - started
        self.stats.prompt_tokens += out["usage"]["prompt_tokens"]
        self.stats.output_tokens += out["usage"]["completion_tokens"]
        self.stats.attempts += 1
        return out["choices"][0]["text"]


def _chat_template(llm):
    """The model's own chat template (from the GGUF file), ready to render messages."""
    from llama_cpp.llama_chat_format import Jinja2ChatFormatter

    eos = llm.detokenize([llm.token_eos()], special=True).decode(errors="ignore")
    bos = llm.detokenize([llm.token_bos()], special=True).decode(errors="ignore")
    return Jinja2ChatFormatter(llm.metadata["tokenizer.chat_template"], eos, bos)


def fixed_prompt_tokens(model: str, models_dir: str = MODELS_DIR, format: str = "json") -> int:
    """How many tokens the fixed part of the prompt takes in this model's own chat template.

    The fixed part is everything before the request: instructions and worked examples. Only
    the tokenizer is loaded, not the weights.
    """
    from llama_cpp import Llama
    from llama_cpp.llama_chat_format import Jinja2ChatFormatter

    card = KNOWN_LLMS[model]
    llm = Llama(model_path=str(Path(models_dir) / card.file), vocab_only=True, verbose=False)
    template = llm.metadata["tokenizer.chat_template"]
    eos = llm.detokenize([llm.token_eos()]).decode(errors="ignore")
    bos = llm.detokenize([llm.token_bos()]).decode(errors="ignore")
    messages = [{"role": "system", "content": instructions(format)}]
    for request, answer in examples(format):
        messages += [{"role": "user", "content": request}, {"role": "assistant", "content": answer}]
    prompt = Jinja2ChatFormatter(template, eos, bos, add_generation_prompt=False)(
        messages=messages
    ).prompt
    return len(llm.tokenize(prompt.encode(), add_bos=False, special=True))
