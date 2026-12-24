"""Load dialogue (JSON or CSV) and glossary (JSON) files."""
from __future__ import annotations

import csv
import json
from dataclasses import replace
from pathlib import Path
from typing import Any

from .models import DialogueEntry

REQUIRED_FIELDS = ("id", "speaker", "text")
CONTAINERS = ("entries", "nodes", "lines")
ALIASES = {
    "id": ("node_id",),
    "speaker": ("speaker_name",),
    "text": ("original_text",),
    "translation": ("translated_text",),
    "next": ("next_id", "target"),
    "choices": ("targets", "children"),
    "start": ("is_start",),
    "end": ("is_end",),
}
CHOICE_KEYS = ("next", "next_node_id", "next_id", "target")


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
    start_id = None
    if isinstance(data, dict):
        start_id = _to_target(data.get("start_node_id"), "'start_node_id'")
        found = [key for key in CONTAINERS if key in data]
        if len(found) > 1:
            raise LoadError(f"use only one of: {', '.join(found)}")
        data = data[found[0]] if found else None
    if not isinstance(data, list):
        raise LoadError('expected a list or an object with an "entries", '
                        '"nodes" or "lines" list')

    entries = []
    for number, item in enumerate(data, start=1):
        if not isinstance(item, dict):
            raise LoadError(f"entry {number} is not an object")
        entries.append(_to_entry(item, f"entry {number}"))
    if start_id is not None:
        if all(e.id != start_id for e in entries):
            raise LoadError(f"start_node_id '{start_id}' does not exist")
        entries = [replace(e, start=True) if e.id == start_id else e
                   for e in entries]
    return entries


def _load_csv(path: Path) -> list[DialogueEntry]:
    reader = csv.DictReader(_read_text(path).splitlines(keepends=True), restval="")
    try:
        columns = set(reader.fieldnames or [])
        missing = [f for f in REQUIRED_FIELDS
                   if not columns & {f, *ALIASES[f]}]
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


def _normalise_fields(item: dict[str, Any], where: str) -> dict[str, Any]:
    """Rename aliases to canonical names; reject contradicting duplicates."""
    result = dict(item)
    for name, aliases in ALIASES.items():
        present = [key for key in (name, *aliases) if key in item]
        if not present:
            continue
        filled = [item[k] for k in present if item[k] not in (None, "", [])]
        if any(value != filled[0] for value in filled[1:]):
            raise LoadError(f"{where}: conflicting values in "
                            f"{', '.join(present)}")
        result[name] = filled[0] if filled else item[present[0]]
    return result


def _to_entry(item: dict[str, Any], where: str) -> DialogueEntry:
    item = _normalise_fields(item, where)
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
        next=_to_target(item.get("next"), f"{where}: 'next'"),
        choices=_to_choices(item.get("choices"), where),
        end=_to_flag(item.get("end"), f"{where}: 'end'"),
        start=_to_flag(item.get("start"), f"{where}: 'start'"),
    )


def _to_target(value: Any, where: str) -> str | None:
    if value is None:
        return None
    if isinstance(value, int) and not isinstance(value, bool):
        return str(value)
    if isinstance(value, str):
        return value.strip() or None
    raise LoadError(f"{where} must be an id")


def _to_choices(value: Any, where: str) -> tuple[str, ...]:
    """Accept a list of ids or {"text", "next"} objects, or "a;b" from CSV."""
    if value is None:
        return ()
    if isinstance(value, str):
        value = [part for part in value.split(";") if part.strip()]
    if not isinstance(value, list):
        raise LoadError(f"{where}: 'choices' must be a list")
    targets = []
    for choice in value:
        if isinstance(choice, dict):
            choice = next((choice[k] for k in CHOICE_KEYS if k in choice), None)
        target = _to_target(choice, f"{where}: choice target")
        if target is None:
            raise LoadError(f"{where}: every choice needs a target id")
        targets.append(target)
    return tuple(targets)


def _to_flag(value: Any, where: str) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    if isinstance(value, str):
        word = value.strip().lower()
        if word in ("true", "yes", "1"):
            return True
        if word in ("false", "no", "0", ""):
            return False
    raise LoadError(f"{where} must be true or false")
