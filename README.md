# Dialogue QA Evaluator

Finds localisation and data errors in game dialogue files before they reach players.

## Features
- Loads JSON and CSV dialogue files
- Graph checks for branching dialogue
- Rule checks with error, warning and info severities
- Markdown, JSON and standalone HTML reports
- Local web interface with filtering and report downloads
- TOML or JSON settings file
- `evaluate` command reporting precision, recall and F1
- Reads files saved by the related dialogue tools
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

## Web interface
```bash
dialogue-qa serve                 # or: python -m dialogue_qa serve
dialogue-qa serve --port 9000 --no-browser
```
The page opens at http://127.0.0.1:8765/. Click **Load sample** for a demo, or upload a JSON/CSV file or paste JSON, then click **Run checks**.

![Web interface showing results for the sample file](https://raw.githubusercontent.com/CD-Portfolio/dialogue-qa-evaluator/main/docs/screenshot.png)

To update `docs/screenshot.png`, run the server, click **Load sample**, capture the window at about 1100 px wide and save it under that name.

The server listens on `127.0.0.1` only by default. It has no authentication, so do not expose it with `--host` on an untrusted network. Uploads are limited to 5 MB, parsed as data, and held in temporary files that are deleted after the check. It is a local tool, not a production web server.

## Reports and settings
```bash
python -m dialogue_qa check examples/sample_dialogue.json --report report.html
python -m dialogue_qa check examples/sample_dialogue.json --format json
python -m dialogue_qa check examples/sample_dialogue.json --config examples/qa.example.toml
```
Config keys: `min_ratio`, `max_ratio`, `disabled_checks`, `glossary`, `model`.
Command-line flags override the file. TOML needs Python 3.11+; on 3.10 use JSON with the same keys.
`--format` without `--report` prints the report.

## Field names and compatibility
| Canonical | Also accepted |
|---|---|
| `id` | `node_id` |
| `speaker` | `speaker_name` |
| `text` | `original_text` |
| `translation` | `translated_text` |
| `next` | `next_id`, `target` (a target ID, not a translation) |
| `choices` | `targets`, `children` (IDs or link objects, not nested nodes) |
| `start` / `end` | `is_start` / `is_end` |
| choice `next` | `next_node_id`, `next_id`, `target` |

The list may be top-level or under `entries`, `nodes` or `lines`; a top-level `start_node_id` is honoured.
Two different values for the same field are rejected. Other fields are ignored.

This covers the JSON formats of [Dialogue Tree Visualizer](https://github.com/CD-Portfolio/Dialogue-Tree-Visualizer)
and [Dialogue Localisation Tool](https://github.com/CD-Portfolio/Dialogue-Localisation-Tool) as of 24 December 2026.
Other tools work only if their files match this mapping.
The Visualizer has no end marker, so each of its endings is reported as `DEAD_END`; disable that check if it is noise.

## Evaluation
On the bundled synthetic set: **precision 0.821, recall 0.821, F1 0.821**.
These figures describe that small set only, not real-world accuracy. See [docs/evaluation.md](https://github.com/CD-Portfolio/dialogue-qa-evaluator/blob/main/docs/evaluation.md).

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
- Done in 0.4: local web interface
- Done in 0.3: evaluation command, HTML report, config file, field aliases, packaging metadata
- Planned: publish to PyPI
- Planned: detect loops with no exit, check choice text
- Planned: independently labelled evaluation data, including LLM review

## Related projects
Dialogue Tree Visualizer and Dialogue Localisation Tool use different JSON formats.
This tool reads both; it does not merge or convert them.

## AI assistance disclosure
I defined the requirements and project design. An AI assistant (Claude) generated
code, tests and documentation, including the 0.2, 0.3 and 0.4 changes and the evaluation data and labels, and proposed
implementation details.

## License
MIT
