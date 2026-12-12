"""The case types every test set must cover, and the decision rules each one exercises.

The labels match the first column of the evaluation table in docs/SPEC.md. The numbers are
sections of docs/decision_rules.md. `python -m eval.coverage` checks all of this.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class CaseType:
    slug: str  # the value of "case_type" in a case file
    label: str  # the name in the spec's evaluation table
    rules: tuple[int, ...]  # sections of docs/decision_rules.md


CASE_TYPES = (
    CaseType("single_item_existing_project", "Single item, existing project", (4,)),
    CaseType("ongoing_task_no_project", "Ongoing task with no project", (3,)),
    CaseType("no_parent_fits", "No project or stream fits", (3, 12)),
    CaseType("repeating_task", "Repeating task", (8,)),
    CaseType("project_or_stream", "Project or stream", (3,)),
    CaseType("list_of_unrelated_items", "List of unrelated items", (2, 6)),
    CaseType("brain_dump_one_project", "Brain-dump that is one project", (2, 5, 11)),
    CaseType("subtask_under_existing_task", "Subtask under an existing task", (3,)),
    CaseType("new_project_existing_domain", "New project in an existing domain", (3, 4)),
    CaseType("new_domain", "New domain", (3,)),
    CaseType("duplicate", "Duplicate", (4,)),
    CaseType("too_vague", "Too vague", (6,)),
    CaseType("self_correction", "Self-correction", (2,)),
    CaseType("talk_about_the_app", "Talk about the app", (2,)),
    CaseType("dates_and_contexts", "Dates and contexts", (7, 16)),
    CaseType("reminder", "Reminder", (7,)),
    CaseType("deadline", "Deadline", (7,)),
    CaseType("appointment", "Appointment", (7, 10)),
    CaseType("waiting_on_person", "Waiting on a person", (9,)),
    CaseType("task_dependency", "Task dependency", (9,)),
    CaseType("unclear_reference", "Unclear reference", (1, 6)),
    CaseType("question_not_a_capture", "Question, not a capture", (1,)),
    CaseType("feedback", "Correction to the assistant", (1,)),
    CaseType("mark_done", "Mark done", (15,)),
    CaseType("reschedule", "Reschedule", (15, 7)),
    CaseType("hand_over", "Hand over", (15, 9)),
    CaseType("partly_done", "Partly done", (15,)),
    CaseType("mixed_add_and_edit", "Add and update together", (1, 15)),
    CaseType("edit_request", "Edit request for phase 2", (1,)),
    CaseType("right_parent_missing", "Right parent missing from candidates", (4,)),
    CaseType("misheard_name", "Misheard name", (4, 11)),
    CaseType("clarification_round", "Clarification round", (14,)),
)

SLUGS = tuple(t.slug for t in CASE_TYPES)
