"""The last resort when no usable proposal can be made: the raw text goes to the Inbox.

Used by the placer when the model fails twice and by the validator when a proposal cannot be
repaired (spec, validation rule 9). The user sorts the item later; nothing is lost.
"""

from core.types import INBOX_ID, Item, Proposal

TITLE_WORDS = 12  # a long input is shortened for the title; the whole text stays in the notes


def inbox_fallback(text: str) -> Proposal:
    words = text.split()
    title = " ".join(words[:TITLE_WORDS]) + (" …" if len(words) > TITLE_WORDS else "")
    item = Item(
        ref="new_1",
        action="create",
        type="task",
        source_span=text,
        parent_id=INBOX_ID,
        title=title,
        gtd_bucket="inbox",
        is_suggested=False,
        notes=text if len(words) > TITLE_WORDS else None,
    )
    return Proposal(intent="capture", items=[item])
