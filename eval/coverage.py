"""Shows that every case type has decision rules and at least one case.

M0 is done only when "the decision rules cover every case type in the evaluation table".
This script makes that checkable. It builds docs/coverage.md and fails when:
  - a case type has no case, or a case names an unknown type
  - a case type points at a decision-rule section that does not exist
  - the evaluation table in docs/SPEC.md and eval/case_types.py list different case types

    python -m eval.coverage            check that docs/coverage.md is up to date
    python -m eval.coverage --write    rewrite docs/coverage.md
"""

import re
import sys
from collections import defaultdict
from pathlib import Path

from eval.case_types import CASE_TYPES, SLUGS
from eval.cases import load_cases

RULES_DOC = Path("docs/decision_rules.md")
SPEC_DOC = Path("docs/SPEC.md")
COVERAGE_DOC = Path("docs/coverage.md")
CASES_DIR = "data/dev"


def rule_sections() -> dict[int, str]:
    """Section number -> title, from the '## N. Title' headings of the decision rules."""
    found = re.findall(r"^## (\d+)\. (.+)$", RULES_DOC.read_text(), flags=re.M)
    return {int(number): title for number, title in found}


def spec_case_types() -> list[str]:
    """The first column of the evaluation table in the spec."""
    text = SPEC_DOC.read_text()
    table = text[text.index("| Case type | Example input |") :]
    table = table[: table.index("\n\n")]
    rows = [line.split("|")[1].strip() for line in table.splitlines()[2:]]
    return rows


def build() -> tuple[str, list[str]]:
    """The coverage document and the list of problems found."""
    sections = rule_sections()
    cases_by_type = defaultdict(list)
    problems = []
    for case in load_cases(CASES_DIR):
        cases_by_type[case["case_type"]].append(case["id"])
        if case["case_type"] not in SLUGS:
            problems.append(f"case {case['id']} has unknown case type {case['case_type']!r}")

    in_spec = spec_case_types()
    in_code = [t.label for t in CASE_TYPES]
    problems += [f"{label!r} is in the spec's evaluation table only" for label in in_spec
                 if label not in in_code]  # fmt: skip
    problems += [f"{label!r} is in eval/case_types.py only" for label in in_code
                 if label not in in_spec]  # fmt: skip

    lines = [
        "# Coverage: case types, decision rules and cases",
        "",
        "Written by `make coverage`. Do not edit by hand.",
        "",
        "Every case type in the spec's evaluation table, the sections of",
        "`docs/decision_rules.md` that decide it, and the development cases that test it.",
        "",
        "| Case type | Decision rules | Cases |",
        "| --- | --- | --- |",
    ]
    for case_type in CASE_TYPES:
        missing = [n for n in case_type.rules if n not in sections]
        problems += [f"{case_type.label}: decision rules have no section {n}" for n in missing]
        rules = ", ".join(f"{n}. {sections[n]}" for n in case_type.rules if n in sections)
        ids = cases_by_type.get(case_type.slug, [])
        if not ids:
            problems.append(f"{case_type.label}: no case")
        lines.append(f"| {case_type.label} | {rules} | {', '.join(ids) or 'none'} |")
    total = sum(len(v) for v in cases_by_type.values())
    lines += ["", f"{len(CASE_TYPES)} case types, {total} cases."]
    return "\n".join(lines) + "\n", problems


def main() -> int:
    document, problems = build()
    if "--write" in sys.argv:
        COVERAGE_DOC.write_text(document)
        print(f"wrote {COVERAGE_DOC}")
    elif not COVERAGE_DOC.exists() or COVERAGE_DOC.read_text() != document:
        problems.append(f"{COVERAGE_DOC} is out of date; run `make coverage`")
    for problem in problems:
        print("PROBLEM:", problem)
    if not problems:
        print(f"coverage OK: {len(CASE_TYPES)} case types, each with rules and at least one case")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
