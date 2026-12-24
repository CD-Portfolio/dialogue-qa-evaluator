"""Load dialogue (JSON or CSV) and glossary (JSON) files."""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from .models import DialogueEntry

REQUIRED_FIELDS = ("id", "speaker", "text")


class LoadError(ValueError):
    """An input file is missing, unreadable or malformed."""


def load_dialogue(path: str | Path) -> list[DialogueEntry]:
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == ".json":
        return _load_json(path)
    if suffix == ".csv":
        return _load_csv(path)
    raise LoadError(f"unsupported file type '{suffix}' (use .json or .csv)")


def load_glossary(path: str | Path) -> dict[str, str]:
    """Load a {"source term": "required translation"} mapping."""
    data = _read_json(Path(path))
    if not isinstance(data, dict):
        raise LoadError("glossary must be a JSON object")
    for source, target in data.items():
        if not source.strip() or not isinstance(target, str) or not target.strip():
            raise LoadError(f"glossary term '{source}' needs non-empty strings")
    return data


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8-sig")  # tolerates Excel's BOM
    except (OSError, UnicodeDecodeError) as exc:
        raise LoadError(f"cannot read {path}: {exc}") from exc


def _read_json(path: Path) -> Any:
    try:
        return json.loads(_read_text(path))
    except json.JSONDecodeError as exc:
        raise LoadError(f"invalid JSON in {path}: {exc}") from exc


def _load_json(path: Path) -> list[DialogueEntry]:
    data = _read_json(path)
    if isinstance(data, dict):
        data = data.get("entries")
    if not isinstance(data, list):
        raise LoadError('expected a list or an object with an "entries" list')

    entries = []
    for number, item in enumerate(data, start=1):
        if not isinstance(item, dict):
            raise LoadError(f"entry {number} is not an object")
        entries.append(_to_entry(item, f"entry {number}"))
    return entries


def _load_csv(path: Path) -> list[DialogueEntry]:
    reader = csv.DictReader(_read_text(path).splitlines(keepends=True), restval="")
    try:
        missing = [f for f in REQUIRED_FIELDS if f not in (reader.fieldnames or [])]
        if missing:
            raise LoadError(f"CSV is missing columns: {', '.join(missing)}")
        entries = []
        for row in reader:
            where = f"line {reader.line_num}"
            if None in row:
                raise LoadError(f"{where}: too many cells (unquoted comma?)")
            entries.append(_to_entry(row, where))
    except csv.Error as exc:
        raise LoadError(f"invalid CSV in {path}: {exc}") from exc
    return entries


def _to_entry(item: dict[str, Any], where: str) -> DialogueEntry:
    missing = [f for f in REQUIRED_FIELDS if f not in item]
    if missing:
        raise LoadError(f"{where}: missing fields: {', '.join(missing)}")

    entry_id = item["id"]
    if isinstance(entry_id, int):
        entry_id = str(entry_id)
    if not isinstance(entry_id, str) or not entry_id.strip():
        raise LoadError(f"{where}: id must be a non-empty string or integer")

    values: dict[str, str | None] = {}
    for field in ("speaker", "text", "translation"):
        value = item.get(field)
        if value is not None and not isinstance(value, str):
            raise LoadError(f"{where}: '{field}' must be a string")
        values[field] = value

    return DialogueEntry(
        id=entry_id.strip(),
        speaker=values["speaker"] or "",
        text=values["text"] or "",
        translation=values["translation"],
    )
