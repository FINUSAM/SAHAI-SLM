"""The M0 'Done when' checks, as tests: the dev set runs end to end and the rules cover every case type."""

from eval import coverage
from eval.case_types import CASE_TYPES
from eval.cases import load_cases
from eval.run_eval import report, run_all


def test_every_case_type_has_decision_rules_and_a_case():
    document, problems = coverage.build()
    assert problems == []
    assert coverage.COVERAGE_DOC.read_text() == document, "run `make coverage`"


def test_every_case_passes_through_the_pipeline_with_the_mock_placer():
    rows = run_all(load_cases("data/dev"), "config.yaml")
    assert [r["id"] for r in rows if not r["passed"]] == []
    assert {r["case_type"] for r in rows} == {t.slug for t in CASE_TYPES}
    assert "all checks passed" in report(rows, "mock")
