# Coverage: case types, decision rules and cases

Written by `make coverage`. Do not edit by hand.

Every case type in the spec's evaluation table, the sections of
`docs/decision_rules.md` that decide it, and the development cases that test it.

| Case type | Decision rules | Cases |
| --- | --- | --- |
| Single item, existing project | 4. Existing or new | s01, b01, b04, b05, b53, b63, b69, b70, b71, b74, b81, b83, c01 |
| Ongoing task with no project | 3. Choosing the type | c30, b22, b54, b55, b65, b77, b80, b87, b88, c02 |
| No project or stream fits | 3. Choosing the type, 12. Tie-breakers | e01 |
| Repeating task | 8. Repeats | s04, b20, b21, c03 |
| Project or stream | 3. Choosing the type | b45, c04 |
| List of unrelated items | 2. Splitting, 6. When to ask | b27, b29, c05 |
| Brain-dump that is one project | 2. Splitting, 5. Stated or suggested, 11. Titles and notes | b28, c06 |
| Subtask under an existing task | 3. Choosing the type | b25, b26, b56, b72, c07 |
| New project in an existing domain | 3. Choosing the type, 4. Existing or new | b23, b24, c08 |
| New domain | 3. Choosing the type | c24 |
| Duplicate | 4. Existing or new | c29, s03, b06, b07, b60, b62, b66, b73, b76, b82, c09 |
| Too vague | 6. When to ask | b30, c10 |
| Self-correction | 2. Splitting | b48, c11 |
| Talk about the app | 2. Splitting | c12 |
| Dates and contexts | 7. Dates and times, 16. Contexts | c21, b47 |
| Reminder | 7. Dates and times | b32, c13 |
| Deadline | 7. Dates and times | b33, b34, c14 |
| Appointment | 7. Dates and times, 10. Structure rules | c22, c23, b35 |
| Waiting on a person | 9. People and waiting | s05, b17, b18, b36, c15 |
| Task dependency | 9. People and waiting | c43, b19, c16 |
| Unclear reference | 1. Intent, 6. When to ask | c41, c17 |
| Question, not a capture | 1. Intent | c18 |
| Correction to the assistant | 1. Intent | c40 |
| Mark done | 15. Updates to existing items | c31, c32, s06, b08, b09, b10, b11, b41, b57, b61, b64, b68, b75, b79, b84, b86, c19 |
| Reschedule | 15. Updates to existing items, 7. Dates and times | c33, c34, c35, b12, b13, b59, b78 |
| Hand over | 15. Updates to existing items, 9. People and waiting | c36, c37, s07, b14, b15, b37, b58, b67 |
| Partly done | 15. Updates to existing items | c38, b16 |
| Add and update together | 1. Intent, 15. Updates to existing items | c39, b40 |
| Edit request for phase 2 | 1. Intent | c42 |
| Right parent missing from candidates | 4. Existing or new | c25, c26 |
| Misheard name | 4. Existing or new, 11. Titles and notes | c28, s02, b02, b03, b42, b43, b44, b85, c20 |
| Clarification round | 14. Clarification rounds | c27, b49 |

32 case types, 132 cases.
