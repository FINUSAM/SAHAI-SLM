# Kickoff prompt

Paste everything below the line into the coding agent, with this folder as its working directory.

---

You are starting a new project in this folder: the Sahai Capture Engine prototype. It turns
dictated text into proposed GTD items (projects, streams, tasks, subtasks, reminders, deadlines,
repeats, waiting-on-a-person items) and files them into an existing GTD tree, using rules,
retrieval over the tree, and a small on-device language model. The folder currently holds only
documents and data, no code.

Do this, in order.

**1. Read.** Read `CLAUDE.md` first and follow it for the whole project. Then read all of
`docs/SPEC.md`, `docs/decision_rules.md`, `docs/speech_style.md`,
`contracts/proposal.schema.json`, `data/seed_trees/demo_tree.json` and
`data/dev/starter_cases.jsonl`.

**2. Report back before writing any code.** Reply with:

- A summary of the project in about ten lines, so I can check we agree.
- Every place where the documents contradict each other or leave something undefined.
- Any starter case in `data/dev/starter_cases.jsonl` that you think breaks the decision rules or
  the schema.
- The open questions from the spec that block M0 or M1, asked as one numbered list. Two of them
  matter most: whether marking done, rescheduling and handing over move into phase 1, and
  whether tasks can sit directly under a domain.

Then stop and wait for my answers.

**3. Plan M0.** After I answer, post the M0 plan: the files you will create, the database
schema, the shared types, and the commands `make test`, `make run` and `make eval`. Wait for my
OK.

**4. Build M0.** Build it, run the tests, and report against the "Done when" line for M0 in the
spec. M0 uses `placer: mock`; no model is downloaded yet. Stop there. Do not start M1 until I
say so.

Ground rules for this session:

- This session covers M0 only. No model downloads, no paid API calls, no training.
- If the spec is wrong or something cannot be done as written, tell me and propose a change.
  Do not work around it silently.
- Keep the code modular and easy to read. I will port most of it to Dart later, one module at a
  time, so each module must be understandable on its own.
- Look up current docs for any library before using it.
