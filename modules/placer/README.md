# placer

Decides what the input means and where each item goes: a small instruct model run by
llama.cpp, with a grammar that forces valid output. The output format is
`contracts/proposal.schema.json`.

| File | What it is |
| --- | --- |
| `interface.py` | The `Placer` protocol |
| `mock.py` | The stand-in: returns the written answer for a text it knows, and files any other text as one Inbox item |
| `llamacpp.py` | The real placer: builds the prompt and grammar, calls the model, reads the answer, retries once, else sends the text to the Inbox |
| `labels.py` | Per-request labels: C1… for candidates (shuffled), P1… people, T1… dates, R1… repeats, INBOX |
| `codec.py` | The model's raw JSON (labels, short keys) to a proposal, and back |
| `grammar.py` | The GBNF grammar for one request: fixed key order, one shape per action, only offered labels |
| `compact.py` | The compact raw format (`format: compact`): one line per item instead of JSON. Reads and writes the lines and builds its grammar, in which a quote can only be the user's own words |
| `prompt.py` | Builds the request text; loads the fixed part from `prompt_files/` |
| `prompt_files/` | `instructions.txt` (the decision rules, condensed), `examples.jsonl` (six worked examples on an invented tree), `split_instructions.txt` (pass one of two), `instructions_compact.txt` (the same rules for the compact format) |
| `known_models.py` | The candidate models, pinned revisions and checked licences |
| `download.py` | `make llm LLM=<name>` |

## How a request runs

1. Labels are handed out. The model never sees a stored ID, a date or a repeat rule.
2. The prompt is the fixed part (instructions, then the worked examples as chat turns) and the
   request: now and the time zone, the candidates with their paths, people, dates, repeats,
   contexts, exact name matches, the message, and in a clarification round the previous
   proposal and the answers. The fixed part comes first so llama.cpp keeps it cached.
3. The grammar allows only this request's labels, so the model cannot write an unknown ID
   or a date. It makes the output well-formed, not correct: the validator checks the rest.
4. The raw answer is mapped back to stored IDs and values. A repeat label also sets `due` to the
   repeat's next date (spec, output contract).
5. If the answer cannot be read, the model is asked once more with a little randomness. If
   that fails too, the whole text goes to the Inbox.

With `passes: 2` the pipeline first calls `split`, retrieves candidates for each part, and then
calls `propose` once with all of them.

The model writes either JSON (`format: json`, the default) or one line per item
(`format: compact`, a quarter of the tokens; see `docs/m2_results.md`). Both map to the same
proposal; the worked examples are stored once and shown in the chosen format.

Tests of grammars use `tests/gbnf_match.py`, a small GBNF matcher, so they run without a model.
