"""Loads the JSON Schemas in contracts/ and checks data against them.

The schemas refer to each other by file name ("person.schema.json"), so they are loaded
together into one registry.
"""

import json
from functools import cache
from pathlib import Path

from jsonschema import Draft202012Validator
from referencing import Registry, Resource

CONTRACTS_DIR = Path(__file__).resolve().parent.parent / "contracts"


@cache
def schemas() -> dict[str, dict]:
    """Every schema in contracts/, keyed by short name: 'proposal', 'node', ..."""
    found = {}
    for path in sorted(CONTRACTS_DIR.glob("*.schema.json")):
        found[path.name.removesuffix(".schema.json")] = json.loads(path.read_text())
    return found


@cache
def _validator(name: str) -> Draft202012Validator:
    resources = [(s["$id"], Resource.from_contents(s)) for s in schemas().values()]
    registry = Registry().with_resources(resources)
    return Draft202012Validator(schemas()[name], registry=registry)


def schema_errors(name: str, data: object) -> list[str]:
    """Why `data` does not match the schema called `name`. Empty when it matches."""
    errors = sorted(_validator(name).iter_errors(data), key=lambda e: list(e.absolute_path))
    return [f"{'/'.join(str(p) for p in e.absolute_path) or '(root)'}: {e.message}" for e in errors]
