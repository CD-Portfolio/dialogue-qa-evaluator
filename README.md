# Dialogue QA Evaluator

Finds localisation and data errors in game dialogue files before they reach players.

## Features
- Loads JSON and CSV dialogue files
- Graph checks for branching dialogue
- Rule checks with error, warning and info severities
- Markdown and JSON reports
- Optional translation review with a local [Ollama](https://ollama.com) model, using neighbouring lines as context
- No runtime dependencies and no paid APIs

| Code | Severity | Meaning |
|---|---|---|
| `EMPTY_TEXT` | error | Source line is blank |
| `DUPLICATE_ID` | error | ID appears more than once |
| `MISSING_VARIABLE` | error | `{name}`-style placeholder lost in translation |
| `UNKNOWN_VARIABLE` | error | Translation has a placeholder the source lacks |
| `EMPTY_TRANSLATION` | warning | File has translations but this one is blank |
| `LENGTH_RATIO` | warning | Translation is unusually short or long |
| `GLOSSARY_TERM` | warning | Required term not used |
| `PUNCTUATION_MISMATCH` | warning | Sentence endings differ |
| `BROKEN_TRANSITION` | error | `next` or a choice points to a missing ID |
| `UNREACHABLE_NODE` | warning | No path from any start entry |
| `DEAD_END` | warning | No outgoing link and not marked `end` |
| `LLM_REVIEW` | info | Local model questions meaning or tone |

## Usage
```bash
pip install -e ".[dev]"
python -m dialogue_qa check examples/sample_dialogue.json \
    --glossary examples/glossary.json --report report.md
```
The sample contains deliberate errors, so the command exits with code 1.
Exit codes: `0` no errors, `1` errors found, `2` could not run.

For the LLM check, install Ollama, then:
```bash
ollama pull llama3.2
python -m dialogue_qa check examples/sample_dialogue.json --llm --model llama3.2
```
If Ollama is unavailable, rule results are still reported, with a note.
The prompt includes the previous and next source lines. In branching files these follow the links (up to three each way); otherwise file order is used.

## Input format
JSON (a list, or an object with an `entries` list) or CSV with the same column names.
`id`, `speaker` and `text` are required; `translation` is optional.
```json
{"id": "intro_01", "speaker": "Mira", "text": "Hi, {name}!", "translation": "¡Hola, {name}!"}
```
The glossary is a JSON object mapping source terms to required translations.

## Graph format
All branching fields are optional. Graph checks run only if at least one entry uses one of them.

| Field | Value |
|---|---|
| `next` | ID of the following entry |
| `choices` | List of IDs, or objects such as `{"text": "Trade", "next": "trade"}` |
| `start` | `true` for an entry point; if none is marked, the first entry is used |
| `end` | `true` for an intended ending |

```json
[
  {"id": "a", "speaker": "Guard", "text": "Halt!", "start": true,
   "choices": [{"text": "Trade", "next": "b"}]},
  {"id": "b", "speaker": "Guard", "text": "Go ahead.", "end": true}
]
```
In CSV, use columns with the same names and separate choice IDs with `;`.

Try the sample with one error of each graph type:
```bash
python -m dialogue_qa check examples/sample_graph.json
```

## Architecture
```
file -> loaders.py -> DialogueEntry -> checks.py + graph.py -> Issue -> report.py
                                   \-> llm.py (opt.) -/
```
`cli.py` connects the steps and `models.py` defines the shared types.

## Limitations
- One translation per entry, so one target language per file
- Placeholders must look like `{name}`; format specifiers and ICU plurals are not parsed
- Glossary matching ignores inflection, and source terms need word boundaries (unsuitable for Chinese or Japanese sources)
- Character count is a rough proxy for on-screen width
- LLM findings can be wrong or miss errors, and have not been benchmarked
- Choice button text is not translated or checked
- Conditions and variables on branches are not modelled, so reachability assumes every link can be taken
- Loops with no way to reach an ending are not reported

## Roadmap
- Done in 0.2: graph checks, LLM context lines, CI on Python 3.10-3.12
- Planned: detect loops with no exit
- Planned: check choice text translations
- Planned: measure LLM review precision and recall on a labelled set

## Related projects
This tool uses a dialogue format shared with my Dialogue Tree Visualizer and
Dialogue Localisation Tool projects.

## AI assistance disclosure
I defined the requirements and project design. An AI assistant (Claude) generated
code, tests and documentation, including the 0.2 changes, and proposed
implementation details.
