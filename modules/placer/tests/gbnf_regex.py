"""For tests: a GBNF grammar without recursion, as one Python regular expression.

llama.cpp has no way to ask "does this text match the grammar" without a model, so the tests
turn the grammar into a regex and match the worked examples against it. Only the GBNF the
placer writes is supported: literals, character classes, rule names, ( ) | ? * +.
"""

import re

_PIECE = re.compile(r'"((?:[^"\\]|\\.)*)"|(\[(?:[^\]\\]|\\.)*\])|([A-Za-z][\w-]*)|([()|?*+])|\s+')


def to_regex(grammar: str, root: str = "root") -> str:
    rules = {}
    for line in grammar.strip().splitlines():
        name, body = line.split(" ::= ", 1)
        rules[name.strip()] = body
    cache: dict[str, str] = {}

    def expand(name: str, depth: int = 0) -> str:
        if depth > 50:
            raise ValueError("the grammar is recursive")
        if name in cache:
            return cache[name]
        out = []
        for m in _PIECE.finditer(rules[name]):
            literal, charclass, ref, op = m.groups()
            if literal is not None:
                out.append(re.escape(_unescape(literal)))
            elif charclass:
                out.append(charclass)
            elif ref:
                out.append(f"(?:{expand(ref, depth + 1)})")
            elif op:
                out.append(op)
        cache[name] = "".join(out)
        return cache[name]

    return expand(root)


def _unescape(literal: str) -> str:
    return re.sub(r"\\(.)", lambda m: {"n": "\n", "t": "\t"}.get(m.group(1), m.group(1)), literal)


def matches(grammar: str, text: str) -> bool:
    return re.fullmatch(to_regex(grammar), text, re.DOTALL) is not None
