"""For tests: does a text match a GBNF grammar?

llama.cpp has no way to ask "does this text match the grammar" without a model, so the tests
use this small matcher instead. Only the GBNF the placer writes is supported: literals,
character classes, rule names, ( ) | ? * +. Recursion is not needed and not supported.

The matcher works out, for each piece of the grammar and each position in the text, every
position where that piece can end. Results are remembered, so a long chain of rules (the
quote rule has one per word of the message) stays fast.
"""

import re
from functools import cache

_PIECE = re.compile(r'"((?:[^"\\]|\\.)*)"|(\[(?:[^\]\\]|\\.)*\])|([A-Za-z][\w-]*)|([()|?*+])|\s+')


def matches(grammar: str, text: str, root: str = "root") -> bool:
    rules = {}
    for line in grammar.strip().splitlines():
        name, body = line.split(" ::= ", 1)
        rules[name.strip()] = _parse(body)
    for name, node in rules.items():  # llama.cpp refuses a grammar that names a missing rule
        if missing := _refs(node) - rules.keys():
            raise ValueError(f"rule {name} uses undefined rules {sorted(missing)}")

    @cache
    def rule_ends(name: str, pos: int) -> frozenset[int]:
        return frozenset(ends(rules[name], pos))

    def ends(node: tuple, pos: int) -> set[int]:
        kind = node[0]
        if kind == "lit":
            return {pos + len(node[1])} if text.startswith(node[1], pos) else set()
        if kind == "class":
            return {pos + 1} if pos < len(text) and node[1].fullmatch(text[pos]) else set()
        if kind == "ref":
            return set(rule_ends(node[1], pos))
        if kind == "alt":
            return set().union(*(ends(n, pos) for n in node[1]))
        if kind == "seq":
            here = {pos}
            for part in node[1]:
                here = set().union(*(ends(part, p) for p in here)) if here else set()
            return here
        # "?", "*" and "+"
        inner, out = node[1], set()
        if kind in "?*":
            out.add(pos)
        frontier = ends(inner, pos)
        while frontier - out:
            new = frontier - out
            out |= new
            if kind == "?":
                break
            frontier = set().union(*(ends(inner, p) for p in new))
        return out

    return len(text) in rule_ends(root, 0)


def _parse(body: str) -> tuple:
    tokens = []
    for m in _PIECE.finditer(body):
        literal, charclass, ref, op = m.groups()
        if literal is not None:
            tokens.append(("lit", _unescape(literal)))
        elif charclass:
            tokens.append(("class", re.compile(charclass, re.DOTALL)))
        elif ref:
            tokens.append(("ref", ref))
        elif op:
            tokens.append(("op", op))
    node, rest = _alternatives(tokens)
    if rest:
        raise ValueError(f"cannot read {body!r}")
    return node


def _alternatives(tokens: list) -> tuple[tuple, list]:
    options = []
    while True:
        seq, tokens = _sequence(tokens)
        options.append(seq)
        if tokens and tokens[0] == ("op", "|"):
            tokens = tokens[1:]
            continue
        return (options[0] if len(options) == 1 else ("alt", options)), tokens


def _sequence(tokens: list) -> tuple[tuple, list]:
    parts = []
    while tokens and tokens[0] not in (("op", "|"), ("op", ")")):
        token, tokens = tokens[0], tokens[1:]
        if token == ("op", "("):
            node, tokens = _alternatives(tokens)
            if not tokens or tokens[0] != ("op", ")"):
                raise ValueError("unbalanced brackets")
            tokens = tokens[1:]
        else:
            node = token
        while tokens and tokens[0][0] == "op" and tokens[0][1] in "?*+":
            node, tokens = (tokens[0][1], node), tokens[1:]
        parts.append(node)
    return ("seq", parts), tokens


def _refs(node: tuple) -> set[str]:
    kind, value = node
    if kind == "ref":
        return {value}
    if kind in ("alt", "seq"):
        return set().union(*(_refs(n) for n in value)) if value else set()
    if kind in ("?", "*", "+"):
        return _refs(value)
    return set()


def _unescape(literal: str) -> str:
    return re.sub(r"\\(.)", lambda m: {"n": "\n", "t": "\t"}.get(m.group(1), m.group(1)), literal)
