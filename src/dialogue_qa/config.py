"""Optional settings file (TOML or JSON)."""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .loaders import LoadError

KNOWN_CODES = frozenset({
    "EMPTY_TEXT", "EMPTY_TRANSLATION", "DUPLICATE_ID", "MISSING_VARIABLE",
    "UNKNOWN_VARIABLE", "LENGTH_RATIO", "GLOSSARY_TERM",
    "PUNCTUATION_MISMATCH", "BROKEN_TRANSITION", "UNREACHABLE_NODE",
    "DEAD_END", "LLM_REVIEW",
})
KEYS = ("min_ratio", "max_ratio", "disabled_checks", "glossary", "model")


@dataclass(frozen=True)
class Config:
    min_ratio: float | None = None
    max_ratio: float | None = None
    disabled_checks: frozenset[str] = frozenset()
    glossary: Path | None = None
    model: str | None = None


def _parse(path: Path) -> Any:
    suffix = path.suffix.lower()
    if suffix not in (".toml", ".json"):
        raise LoadError("config file must end in .toml or .json")
    try:
        text = path.read_text(encoding="utf-8-sig")
        if suffix == ".json":
            return json.loads(text)
        try:
            import tomllib
        except ModuleNotFoundError:
            raise LoadError("TOML config needs Python 3.11+; "
                            "use a .json config on 3.10") from None
        return tomllib.loads(text)
    except LoadError:
        raise
    except (OSError, ValueError) as exc:
        raise LoadError(f"cannot load config {path}: {exc}") from exc


def load_config(path: str | Path) -> Config:
    path = Path(path)
    data = _parse(path)
    if not isinstance(data, dict):
        raise LoadError("config must be a table/object")
    unknown = sorted(set(data) - set(KEYS))
    if unknown:
        raise LoadError(f"unknown config keys: {', '.join(unknown)}")

    for key in ("min_ratio", "max_ratio"):
        value = data.get(key)
        if value is not None and (
                isinstance(value, bool) or not isinstance(value, (int, float))
                or not math.isfinite(value)):
            raise LoadError(f"'{key}' must be a number")
    for key in ("glossary", "model"):
        value = data.get(key)
        if value is not None and (not isinstance(value, str) or not value):
            raise LoadError(f"'{key}' must be a non-empty string")

    disabled = data.get("disabled_checks", [])
    if not isinstance(disabled, list) or not all(
            isinstance(code, str) for code in disabled):
        raise LoadError("'disabled_checks' must be a list of codes")
    bad = sorted(set(disabled) - KNOWN_CODES)
    if bad:
        raise LoadError(f"unknown check codes: {', '.join(bad)}")

    glossary = data.get("glossary")
    return Config(
        min_ratio=data.get("min_ratio"),
        max_ratio=data.get("max_ratio"),
        disabled_checks=frozenset(disabled),
        # A relative glossary path is relative to the config file.
        glossary=path.parent / glossary if glossary else None,
        model=data.get("model"),
    )
