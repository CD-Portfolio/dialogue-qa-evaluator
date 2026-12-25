"""Deterministic rule checks."""
from __future__ import annotations

import re
import unicodedata
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from .graph import check_graph
from .models import DialogueEntry, Issue, Severity

PLACEHOLDER = re.compile(r"\{([A-Za-z_]\w*)\}")
_TRAILING = "\"'”’»)]」』 \t\r\n\u00a0\u202f"
_ENDINGS = {
    ".": "period", "。": "period",
    "?": "question mark", "？": "question mark", "؟": "question mark",
    "!": "exclamation mark", "！": "exclamation mark",
}


@dataclass(frozen=True)
class CheckConfig:
    min_ratio: float = 0.5
    max_ratio: float = 2.0
    min_source_length: int = 10  # ratios on very short lines are mostly noise


def check_duplicate_ids(entries: Iterable[DialogueEntry]) -> list[Issue]:
    seen: set[str] = set()
    issues = []
    for entry in entries:
        if entry.id in seen:
            issues.append(Issue(entry.id, Severity.ERROR, "DUPLICATE_ID",
                                f"id '{entry.id}' is used more than once"))
        seen.add(entry.id)
    return issues


def check_empty(entry: DialogueEntry, expects_translation: bool) -> list[Issue]:
    issues = []
    if not entry.text.strip():
        issues.append(Issue(entry.id, Severity.ERROR, "EMPTY_TEXT",
                            "source text is empty"))
    if expects_translation and not (entry.translation or "").strip():
        issues.append(Issue(entry.id, Severity.WARNING, "EMPTY_TRANSLATION",
                            "translation is empty or missing"))
    return issues


def check_variables(entry: DialogueEntry) -> list[Issue]:
    source = Counter(PLACEHOLDER.findall(entry.text))
    target = Counter(PLACEHOLDER.findall(entry.translation or ""))
    issues = []
    for name in sorted(source):
        missing = source[name] - target[name]
        if missing > 0:
            detail = "is missing from the translation" if target[name] == 0 else (
                f"appears {target[name]} time(s) in the translation, "
                f"but {source[name]} time(s) in the source")
            issues.append(Issue(entry.id, Severity.ERROR, "MISSING_VARIABLE",
                                f"{{{name}}} {detail}"))
    for name in sorted(target):
        extra = target[name] - source[name]
        if extra > 0:
            detail = "is in the translation but not the source" if source[name] == 0 else (
                f"appears {target[name]} time(s) in the translation, "
                f"but {source[name]} time(s) in the source")
            issues.append(Issue(entry.id, Severity.ERROR, "UNKNOWN_VARIABLE",
                                f"{{{name}}} {detail}"))
    return issues


def check_length_ratio(entry: DialogueEntry, config: CheckConfig) -> list[Issue]:
    source_length = len(entry.text.strip())
    if source_length < max(config.min_source_length, 1):
        return []
    ratio = len((entry.translation or "").strip()) / source_length
    if config.min_ratio <= ratio <= config.max_ratio:
        return []
    return [Issue(entry.id, Severity.WARNING, "LENGTH_RATIO",
                  f"translation/source length ratio is {ratio:.2f} "
                  f"(expected {config.min_ratio}-{config.max_ratio})")]


def _normalise(value: str) -> str:
    return unicodedata.normalize("NFC", value).casefold()


def check_glossary(entry: DialogueEntry,
                   glossary: Mapping[str, str]) -> list[Issue]:
    source = _normalise(entry.text)
    target = _normalise(entry.translation or "")
    issues = []
    for term, required in glossary.items():
        pattern = rf"(?<!\w){re.escape(_normalise(term))}(?!\w)"
        if re.search(pattern, source) and _normalise(required) not in target:
            issues.append(Issue(entry.id, Severity.WARNING, "GLOSSARY_TERM",
                                f"'{term}' should be translated as '{required}'"))
    return issues


def _ending(value: str) -> str:
    value = value.rstrip(_TRAILING)
    if value.endswith(("...", "…")):
        return "ellipsis"
    return _ENDINGS.get(value[-1:], "no punctuation")


def check_punctuation(entry: DialogueEntry) -> list[Issue]:
    source = _ending(entry.text)
    target = _ending(entry.translation or "")
    if source == target:
        return []
    return [Issue(entry.id, Severity.WARNING, "PUNCTUATION_MISMATCH",
                  f"source ends with {source}, translation with {target}")]


def run_checks(entries: list[DialogueEntry],
               glossary: Mapping[str, str] | None = None,
               config: CheckConfig = CheckConfig()) -> list[Issue]:
    expects_translation = any(e.translation is not None for e in entries)
    issues = check_duplicate_ids(entries)
    issues += check_graph(entries)
    for entry in entries:
        issues += check_empty(entry, expects_translation)
        # Comparison checks need both sides; otherwise they only add noise.
        if not entry.text.strip() or not (entry.translation or "").strip():
            continue
        issues += check_variables(entry)
        issues += check_length_ratio(entry, config)
        issues += check_glossary(entry, glossary or {})
        issues += check_punctuation(entry)
    return issues
