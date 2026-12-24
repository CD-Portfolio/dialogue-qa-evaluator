# Dialogue QA Evaluator

![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)

Finds localisation and data errors in game dialogue files before they reach players.

## Why this project exists

Game dialogue breaks quietly. A translator drops a `{name}` placeholder, a glossary term is translated three different ways, an entry ID is duplicated, and nobody notices until a player sees raw variables or broken text on screen.

This tool is the QA step in my dialogue toolchain:

- [Dialogue Tree Visualizer](https://github.com/CD-Portfolio/Dialogue-Tree-Visualizer) shows the branching structure of a conversation.
- [Dialogue Localisation Tool](https://github.com/CD-Portfolio/Dialogue-Localisation-Tool) helps translate the lines.
- **Dialogue QA Evaluator** checks the result automatically, in CI or locally, before release.

It runs fully offline, has no runtime dependencies and uses no paid APIs. An optional local LLM review through Ollama can flag meaning or tone problems that rules cannot catch.

## Features
- Loads JSON and CSV dialogue files
- Rule checks with error, warning and info severities
- Markdown and JSON reports
- Optional translation review with a local [Ollama](https://ollama.com) model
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
| `LLM_REVIEW` | info | Local model questions meaning or tone |

## Usage
```bash
pip install -e ".[dev]"
python -m dialogue_qa check examples/sample_dialogue.json --glossary examples/glossary.json --report report.md
```
The sample contains deliberate errors, so the command exits with code 1. Exit codes: `0` no errors, `1` errors found, `2` could not run.

Example output on the bundled sample (9 entries):

```text
[ERROR] shop_03 DUPLICATE_ID: id 'shop_03' is used more than once
[WARNING] intro_02 GLOSSARY_TERM: 'Aether Crystal' should be translated as 'Cristal de Éter'
[ERROR] intro_03 MISSING_VARIABLE: {name} is missing from the translation
[ERROR] shop_01 MISSING_VARIABLE: {gold} is missing from the translation
[ERROR] shop_01 UNKNOWN_VARIABLE: {oro} is in the translation but not the source
[WARNING] shop_02 PUNCTUATION_MISMATCH: source ends with question mark, translation with period
[WARNING] shop_03 LENGTH_RATIO: translation/source length ratio is 4.42 (expected 0.5-2.0)
[ERROR] quest_01 EMPTY_TEXT: source text is empty
[WARNING] quest_02 EMPTY_TRANSLATION: translation is empty or missing
9 entries: 5 errors, 4 warnings, 0 info
```

For the LLM check, install Ollama, then:
```bash
ollama pull llama3.2
python -m dialogue_qa check examples/sample_dialogue.json --llm --model llama3.2
```
If Ollama is unavailable, rule results are still reported, with a note.

## Input format
JSON (a list, or an object with an `entries` list) or CSV with the same column names. `id`, `speaker` and `text` are required; `translation` is optional.
```json
{"id": "intro_01", "speaker": "Mira", "text": "Hi, {name}!", "translation": "¡Hola, {name}!"}
```
The glossary is a JSON object mapping source terms to required translations.

## Architecture
```
file -> loaders.py -> DialogueEntry -> checks.py ------> Issue -> report.py
                                   \-> llm.py (opt.) -/
```
`cli.py` connects the steps and `models.py` defines the shared types.

## Tests
```bash
python -m pytest
```
28 tests cover loaders, rule checks, reports and the CLI/LLM fallback path.

## Limitations
- One translation per entry, so one target language per file
- Placeholders must look like `{name}`; format specifiers and ICU plurals are not parsed
- Glossary matching ignores inflection, and source terms need word boundaries (unsuitable for Chinese or Japanese sources)
- Character count is a rough proxy for on-screen width
- LLM findings can be wrong or miss errors, and have not been benchmarked
- Dialogue branching and links are not validated yet

## Roadmap
- Graph checks: unreachable nodes, dead ends and broken transitions
- Neighbouring lines as context for the LLM review
- Precision/recall validation on a real dialogue file
- GitHub Actions CI

## Related projects
- [Dialogue Tree Visualizer](https://github.com/CD-Portfolio/Dialogue-Tree-Visualizer)
- [Dialogue Localisation Tool](https://github.com/CD-Portfolio/Dialogue-Localisation-Tool)

## AI assistance disclosure
I defined the requirements and project design. An AI assistant (Claude) generated code, tests and documentation, and proposed implementation details.
