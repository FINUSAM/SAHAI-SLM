"""Reads config.yaml: which implementation each module uses, and where the database is."""

import os
from dataclasses import dataclass, field, replace
from pathlib import Path

import yaml

DEFAULT_CONFIG_PATH = "config.yaml"
CONFIG_ENV_VAR = "SAHAI_CONFIG"


@dataclass
class ModuleChoice:
    use: str  # the implementation's name, for example "mock" or "sqlite"
    options: dict = field(default_factory=dict)  # anything else written under the module


@dataclass
class Config:
    db_path: str
    seed_tree: str | None
    tz: str
    modules: dict[str, ModuleChoice]


def load_config(path: str | None = None) -> Config:
    """Load the config from `path`, else from $SAHAI_CONFIG, else from ./config.yaml."""
    path = path or os.environ.get(CONFIG_ENV_VAR) or DEFAULT_CONFIG_PATH
    raw = yaml.safe_load(Path(path).read_text())
    modules = {}
    for name, entry in raw["modules"].items():
        options = dict(entry)
        modules[name] = ModuleChoice(use=options.pop("use"), options=options)
    return Config(
        db_path=raw["db_path"],
        seed_tree=raw.get("seed_tree"),
        tz=raw["tz"],
        modules=modules,
    )


def stand_ins(seed_tree: str | None = None, cases: str | None = None) -> Config:
    """A config with every module on its stand-in and the tree held in memory.

    For tests and for tools that need a tree but no database file. `cases` is a folder of case
    files for the fake rules and the mock placer to replay.
    """
    replay = {"cases": cases} if cases else {}
    return Config(
        db_path=":memory:",
        seed_tree=seed_tree,
        tz="UTC",
        modules={
            "store": ModuleChoice("memory"),
            "rules": ModuleChoice("fake", dict(replay)),
            "embedder": ModuleChoice("fake"),
            "retrieval": ModuleChoice("fake"),
            "placer": ModuleChoice("mock", dict(replay)),
            "validator": ModuleChoice("passthrough"),
            "scheduler": ModuleChoice("fake"),
        },
    )


def with_choices(config: Config, **choices: ModuleChoice) -> Config:
    """A copy of `config` with some modules switched, for example embedder=ModuleChoice(...)."""
    return replace(config, modules={**config.modules, **choices})
