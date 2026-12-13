"""What the user changed between the proposal they were shown and the version they saved.

Plain data in, plain data out: used by the API to show a capture's correction, and later to
pick the captures worth learning from (M4).
"""

from core.types import Proposal, to_dict


def corrections(shown: Proposal | None, saved: Proposal | None) -> list[dict]:
    """One entry per item ref: kept as shown, edited (which fields), removed, or added.

    Items are matched by ref, which the review keeps. A suggested item that was ticked counts
    as kept; one that was left unticked as removed.
    """
    if saved is None:
        return []
    before = {i["ref"]: i for i in to_dict(shown).get("items", [])} if shown else {}
    after = {i["ref"]: i for i in to_dict(saved).get("items", [])}
    out = []
    for ref, item in before.items():
        if ref not in after:
            out.append({"ref": ref, "change": "removed"})
            continue
        fields = sorted(k for k in set(item) | set(after[ref])
                        if k != "is_suggested" and item.get(k) != after[ref].get(k))  # fmt: skip
        out.append({"ref": ref, "change": "edited", "fields": fields} if fields
                   else {"ref": ref, "change": "kept"})  # fmt: skip
    out += [{"ref": ref, "change": "added"} for ref in after if ref not in before]
    return out
