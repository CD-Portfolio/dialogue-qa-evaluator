"""Precision, recall and F1 of the rule checks against labelled issues."""
from __future__ import annotations

import json
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from .loaders import LoadError
from .models import Issue

Key = tuple[str, str]  # (entry id, code)


@dataclass(frozen=True)
class Score:
    tp: int
    fp: int
    fn: int

    @property
    def precision(self) -> float | None:
        return self.tp / (self.tp + self.fp) if self.tp + self.fp else None

    @property
    def recall(self) -> float | None:
        return self.tp / (self.tp + self.fn) if self.tp + self.fn else None

    @property
    def f1(self) -> float | None:
        total = 2 * self.tp + self.fp + self.fn
        return 2 * self.tp / total if total else None


@dataclass(frozen=True)
class Result:
    per_code: dict[str, Score]
    overall: Score  # micro-average over all issues
    false_positives: list[Key]
    false_negatives: list[Key]


def load_expected(path: str | Path) -> tuple[list[Key], Path | None]:
    """Return expected (id, code) pairs and the glossary the labels assume."""
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        pairs = [(str(x["entry_id"]), str(x["code"])) for x in data["expected"]]
        glossary = data.get("glossary")
        return pairs, path.parent / glossary if glossary else None
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise LoadError(f"cannot load expected issues {path}: {exc}") from exc


def evaluate(issues: Iterable[Issue], expected: Iterable[Key]) -> Result:
    found = Counter((i.entry_id, i.code) for i in issues)
    wanted = Counter(expected)
    tp, fp, fn = found & wanted, found - wanted, wanted - found

    def score(code: str | None) -> Score:
        return Score(*(sum(n for key, n in c.items() if code in (None, key[1]))
                       for c in (tp, fp, fn)))

    codes = sorted({code for _, code in found | wanted})
    return Result({c: score(c) for c in codes}, score(None),
                  sorted(fp.elements()), sorted(fn.elements()))


def format_result(result: Result) -> str:
    """Markdown, also readable in a terminal."""
    def num(value: float | None) -> str:
        return "n/a" if value is None else f"{value:.3f}"

    lines = ["| Code | TP | FP | FN | Precision | Recall | F1 |",
             "|---|---|---|---|---|---|---|"]
    for name, s in [*result.per_code.items(), ("OVERALL", result.overall)]:
        lines.append(f"| {name} | {s.tp} | {s.fp} | {s.fn} | "
                     f"{num(s.precision)} | {num(s.recall)} | {num(s.f1)} |")
    for title, pairs in (("False positives", result.false_positives),
                         ("False negatives", result.false_negatives)):
        lines += ["", f"**{title}**", ""]
        lines += [f"- {entry}: {code}" for entry, code in pairs] or ["- none"]
    return "\n".join(lines) + "\n"
