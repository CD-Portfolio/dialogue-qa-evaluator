# Evaluation

Measured with version 0.3.0 on 24 December 2026. Reproduce with:
```bash
python -m dialogue_qa evaluate examples/eval_dialogue.json examples/eval_expected.json
```

## Method
- 43 synthetic English to Spanish entries with 28 labelled issues.
- A label marks what a human reviewer would call a real defect of that category, including cases the rules cannot detect.
- Issues match on the pair (entry ID, code). Overall figures are micro-averaged. The LLM review is not evaluated.

## Results
| Code | TP | FP | FN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|
| BROKEN_TRANSITION | 2 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| DEAD_END | 1 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| DUPLICATE_ID | 1 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| EMPTY_TEXT | 2 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| EMPTY_TRANSLATION | 2 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| GLOSSARY_TERM | 3 | 1 | 1 | 0.750 | 0.750 | 0.750 |
| LENGTH_RATIO | 2 | 3 | 1 | 0.400 | 0.667 | 0.500 |
| MISSING_VARIABLE | 2 | 0 | 2 | 1.000 | 0.500 | 0.667 |
| PUNCTUATION_MISMATCH | 3 | 1 | 1 | 0.750 | 0.750 | 0.750 |
| UNKNOWN_VARIABLE | 2 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| UNREACHABLE_NODE | 3 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| OVERALL | 23 | 5 | 5 | 0.821 | 0.821 | 0.821 |

**False positives**

- e12: LENGTH_RATIO
- e21: LENGTH_RATIO
- e22: LENGTH_RATIO
- e24: GLOSSARY_TERM
- e25: PUNCTUATION_MISMATCH

**False negatives**

- e26: MISSING_VARIABLE
- e27: MISSING_VARIABLE
- e28: PUNCTUATION_MISMATCH
- e29: GLOSSARY_TERM
- e30: LENGTH_RATIO

## Why the rules miss or over-report
- `LENGTH_RATIO` is the weakest: natural short translations are flagged, and a truncated line within the range passes.
- `MISSING_VARIABLE` does not parse `%s` or `{0}`.
- `GLOSSARY_TERM` does not handle plurals or other senses of a word.
- `PUNCTUATION_MISMATCH` flags deliberate rephrasing and ignores a missing opening `¿`.

## How far to trust this
The data and labels were written by the AI assistant that also wrote the rules, so this is not an independent test.
The mix of easy and hard cases determines the score. The perfect figures for structural checks come from very few, simple examples.
An independent set, labelled by someone who has not read the code, would be a better measure.
