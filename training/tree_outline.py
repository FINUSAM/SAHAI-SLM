"""Turns a GTD tree written as an indented outline into a seed tree file.

Training trees are written by hand as outlines (data/train/trees/*.txt), which are short and
easy to read:

    name: train_founder
    tz: Asia/Kolkata
    description: An invented user for training only.
    people:
      Rizwan ~ Rizvan, Riswan @Lumio
    tree:
    D Lumio ~ Lumia, loom yo
      P Launch the beta ; outcome=Fifty testers use the beta ; due=2027-02-01
        T Write the onboarding emails ; waiting=Rizwan
      S Customer support
        T Answer the weekly support mails ; repeat=FREQ=WEEKLY;BYDAY=MO ; due=2027-01-11
    INBOX
      T Look into the strange charge on the card

A line is a type (D, P, S, T, ST), the title, then "~ aliases" and "; key=value" fields:
outcome, notes, due, remind, starts, follow, defer, waiting (a person's name), repeat
(an RRULE), from (due or completion), context, status (done or dropped), done (the day it was
done). Two spaces of indent per level. IDs are handed out per type in order (D1, P1, S1, T1,
ST1; people PE1). The bucket follows the decision rules: a project's is "project", a task
waiting on someone is "waiting_for", one with a start time "calendar", one in the Inbox "inbox",
else "next_action".

    python -m training.tree_outline data/train/trees data/seed_trees
"""

import json
import re
import sys
from pathlib import Path

PREFIX = {"D": "domain", "P": "project", "S": "stream", "T": "task", "ST": "subtask"}
ID_PREFIX = {"domain": "D", "project": "P", "stream": "S", "task": "T", "subtask": "ST"}
FIELDS = {"outcome": "outcome", "notes": "notes", "due": "due", "remind": "remind_at",
          "starts": "starts_at", "follow": "follow_up_at", "defer": "defer_until",
          "repeat": "repeat", "from": "repeat_from", "context": "context",
          "status": "status"}  # fmt: skip
CONTEXTS = [
    {"name": "calls", "aliases": ["call", "phone", "ring"]},
    {"name": "computer", "aliases": ["email", "online"]},
    {"name": "errands", "aliases": ["pick up", "drop off", "shopping"]},
    {"name": "home", "aliases": ["at home", "reach home"]},
    {"name": "office", "aliases": ["at the office", "in the office"]},
]


def convert(text: str) -> dict:
    header, people_lines, tree_lines, part = {}, [], [], "header"
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line.rstrip() in ("people:", "tree:"):
            part = line.rstrip()[:-1]
        elif part == "header":
            key, value = line.split(":", 1)
            header[key.strip()] = value.strip()
        elif part == "people":
            people_lines.append(line.strip())
        else:
            tree_lines.append(line.rstrip())

    counters: dict[str, int] = {}
    nodes, stack = [], []  # stack: (indent, node)
    by_title: dict[str, str] = {}
    pending_people = []
    for line in tree_lines:
        indent = (len(line) - len(line.lstrip())) // 2
        body = line.strip()
        while stack and stack[-1][0] >= indent:
            stack.pop()
        parent = stack[-1][1] if stack else None
        if body == "INBOX":
            node = {"id": "IN", "type": "inbox", "parent_id": None, "title": "Inbox",
                    "status": "open"}  # fmt: skip
            nodes.append(node)
            stack.append((indent, node))
            continue
        kind, rest = body.split(" ", 1)
        node_type = PREFIX[kind]
        parts = [p.strip() for p in rest.split(" ; ")]
        title, aliases = (parts[0].split(" ~ ", 1) + [""])[:2]
        counters[node_type] = counters.get(node_type, 0) + 1
        node = {"id": f"{ID_PREFIX[node_type]}{counters[node_type]}", "type": node_type,
                "parent_id": parent["id"] if parent else None, "title": title.strip(),
                "status": "open"}  # fmt: skip
        if aliases:
            node["aliases"] = [a.strip() for a in aliases.split(",")]
        for part_text in parts[1:]:
            key, value = part_text.split("=", 1)
            if key == "waiting":
                pending_people.append((node, value.strip()))
            elif key == "done":
                node["status"] = "done"
                node["completed_at"] = f"{value.strip()}T06:00:00Z"
            else:
                node[FIELDS[key]] = value.strip()
        node["gtd_bucket"] = _bucket(node, parent)
        if node["gtd_bucket"] is None:
            del node["gtd_bucket"]
        nodes.append(node)
        by_title[node["title"]] = node["id"]
        stack.append((indent, node))

    people, ids = [], {}
    for n, line in enumerate(people_lines, 1):
        match = re.match(r"^(.*?)(?: ~ (.*?))?(?: @(.*))?$", line)
        name, aliases, domain = match.groups()
        person = {"id": f"PE{n}", "name": name.strip(), "aliases": []}
        if aliases:
            person["aliases"] = [a.strip() for a in aliases.split(",")]
        if domain:
            person["domain_id"] = by_title[domain.strip()]
        people.append(person)
        ids[name.strip()] = person["id"]
    for node, name in pending_people:
        node["waiting_on"] = ids[name]
        node["gtd_bucket"] = "waiting_for"
    if not any(n["type"] == "inbox" for n in nodes):
        nodes.append({"id": "IN", "type": "inbox", "parent_id": None, "title": "Inbox",
                      "status": "open"})  # fmt: skip
    return {"name": header["name"], "description": header.get("description", ""),
            "tz": header.get("tz", "Asia/Kolkata"), "nodes": nodes, "people": people,
            "contexts": CONTEXTS}  # fmt: skip


def _bucket(node: dict, parent: dict | None) -> str | None:
    if node["type"] == "project":
        return "project"
    if node["type"] not in ("task", "subtask"):
        return None
    if node.get("starts_at"):
        return "calendar"
    if parent and parent["type"] == "inbox":
        return "inbox"
    return "next_action"


def main(src: str, dest: str) -> None:
    for path in sorted(Path(src).glob("*.txt")):
        tree = convert(path.read_text())
        out = Path(dest) / f"{tree['name']}.json"
        out.write_text(json.dumps(tree, indent=1, ensure_ascii=False) + "\n")
        print(f"{out}: {len(tree['nodes'])} nodes, {len(tree['people'])} people")


if __name__ == "__main__":
    main(*sys.argv[1:3])
