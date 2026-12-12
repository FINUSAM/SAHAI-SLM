"""The module rules from CLAUDE.md, checked by reading the import lines.

- A module may import core, itself, and another module's interface.py. Nothing else of another module.
- core/pipeline.py is the only file outside modules/ that may import an implementation.
- core does not depend on apps or eval, and modules do not depend on apps, eval or the pipeline.
"""

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def imports(path: Path) -> list[str]:
    found = []
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            found += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.append(node.module)
    return found


def python_files(folder: str) -> list[Path]:
    return [p for p in (ROOT / folder).rglob("*.py") if ".venv" not in p.parts]


def test_modules_touch_each_other_only_through_interfaces():
    broken = []
    for path in python_files("modules"):
        own = path.relative_to(ROOT).parts[1]  # modules/<own>/...
        for name in imports(path):
            parts = name.split(".")
            if parts[0] in ("apps", "eval") or name == "core.pipeline":
                broken.append(f"{path.relative_to(ROOT)} imports {name}")
            if parts[0] == "modules" and len(parts) > 2 and parts[1] != own:
                is_test = "tests" in path.parts
                if parts[2] != "interface" and not is_test:
                    broken.append(f"{path.relative_to(ROOT)} imports {name}")
    assert broken == []


def test_only_the_pipeline_picks_implementations():
    broken = []
    for folder in ("core", "apps", "eval"):
        for path in python_files(folder):
            if path == ROOT / "core" / "pipeline.py" or "tests" in path.parts:
                continue
            for name in imports(path):
                parts = name.split(".")
                if parts[0] == "modules" and parts[-1] != "interface":
                    broken.append(f"{path.relative_to(ROOT)} imports {name}")
    assert broken == []


def test_core_stands_on_its_own():
    broken = [
        f"{path.relative_to(ROOT)} imports {name}"
        for path in python_files("core")
        if "tests" not in path.parts
        for name in imports(path)
        if name.split(".")[0] in ("apps", "eval")
    ]
    assert broken == []


def test_every_module_has_an_interface_a_stand_in_tests_and_a_readme():
    for folder in sorted((ROOT / "modules").iterdir()):
        if not folder.is_dir() or folder.name.startswith("__"):
            continue
        assert (folder / "interface.py").exists(), folder.name
        assert (folder / "README.md").exists(), folder.name
        assert list((folder / "tests").glob("test_*.py")), folder.name
        stand_ins = [p.name for p in folder.glob("*.py")
                     if p.stem in ("fake", "mock", "passthrough", "memory_store")]  # fmt: skip
        assert stand_ins, f"{folder.name} has no stand-in implementation"
