"""Chat examples -> prompt and completion text, rendered the way the placer renders them.

At run time `modules/placer/llamacpp.py` renders the conversation with the model's own chat
template, thinking turned off, and the model writes the answer after the generation prompt.
Training must see exactly that text, so the prompt is rendered here with the same switches and
the completion is the answer followed by the template's own end-of-turn marker. Loss is then
taken on the completion only.

No torch here: `render` takes the tokenizer's apply_chat_template, so it can be tested alone.
"""

from collections.abc import Callable

Template = Callable[..., str]  # tokenizer.apply_chat_template with tokenize=False


def end_of_turn(template: Template) -> str:
    """The token the template writes after an assistant message ("<|im_end|>" and the like),
    without the newline that may follow it. The model learns to stop by writing it; the
    trainer is told it is the end token, so it does not add another."""
    marker = "SAHAI-END-PROBE"
    messages = [{"role": "user", "content": "x"}, {"role": "assistant", "content": marker}]
    full = template(messages, tokenize=False, enable_thinking=False)
    end = full[full.rindex(marker) + len(marker) :].strip()
    if not end:
        raise ValueError("the chat template writes nothing after an answer")
    return end


def render(messages: list[dict], template: Template, end: str) -> dict[str, str]:
    """One chat example (system, user, assistant) -> {"prompt": ..., "completion": ...}."""
    *context, answer = messages
    if answer["role"] != "assistant":
        raise ValueError("the last message must be the answer")
    prompt = template(context, tokenize=False, add_generation_prompt=True, enable_thinking=False)
    return {"prompt": prompt, "completion": answer["content"] + end}
