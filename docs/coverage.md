# Coverage: case types, decision rules and cases

Written by `make coverage`. Do not edit by hand.

Every case type in the spec's evaluation table, the sections of
`docs/decision_rules.md` that decide it, and the development cases that test it.

| Case type | Decision rules | Cases |
| --- | --- | --- |
| Single item, existing project | 4. Existing or new | s01, c01 |
| Ongoing task with no project | 3. Choosing the type | c30, c02 |
| No project or stream fits | 3. Choosing the type, 12. Tie-breakers | e01 |
| Repeating task | 8. Repeats | s04, c03 |
| Project or stream | 3. Choosing the type | c04 |
| List of unrelated items | 2. Splitting, 6. When to ask | c05 |
| Brain-dump that is one project | 2. Splitting, 5. Stated or suggested, 11. Titles and notes | c06 |
| Subtask under an existing task | 3. Choosing the type | c07 |
| New project in an existing domain | 3. Choosing the type, 4. Existing or new | c08 |
| New domain | 3. Choosing the type | c24 |
| Duplicate | 4. Existing or new | c29, s03, c09 |
| Too vague | 6. When to ask | c10 |
| Self-correction | 2. Splitting | c11 |
| Talk about the app | 2. Splitting | c12 |
| Dates and contexts | 7. Dates and times, 16. Contexts | c21 |
| Reminder | 7. Dates and times | c13 |
| Deadline | 7. Dates and times | c14 |
| Appointment | 7. Dates and times, 10. Structure rules | c22, c23 |
| Waiting on a person | 9. People and waiting | s05, c15 |
| Task dependency | 9. People and waiting | c43, c16 |
| Unclear reference | 1. Intent, 6. When to ask | c41, c17 |
| Question, not a capture | 1. Intent | c18 |
| Correction to the assistant | 1. Intent | c40 |
| Mark done | 15. Updates to existing items | c31, c32, s06, c19 |
| Reschedule | 15. Updates to existing items, 7. Dates and times | c33, c34, c35 |
| Hand over | 15. Updates to existing items, 9. People and waiting | c36, c37, s07 |
| Partly done | 15. Updates to existing items | c38 |
| Add and update together | 1. Intent, 15. Updates to existing items | c39 |
| Edit request for phase 2 | 1. Intent | c42 |
| Right parent missing from candidates | 4. Existing or new | c25, c26 |
| Misheard name | 4. Existing or new, 11. Titles and notes | c28, s02, c20 |
| Clarification round | 14. Clarification rounds | c27 |

32 case types, 51 cases.
