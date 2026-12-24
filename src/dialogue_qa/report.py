"""Render results as Markdown or JSON."""
from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

from .models import Issue, Severity


def summarize(issues: Sequence[Issue]) -> dict[str, int]:
    counts = {severity.value: 0 for severity in Severity}
    for issue in issues:
        counts[issue.severity.value] += 1
    return counts


def to_json(issues: Sequence[Issue], source: str, total_entries: int,
            notes: Sequence[str] = ()) -> str:
    data = {
        "source": source,
        "total_entries": total_entries,
        "summary": summarize(issues),
        "notes": list(notes),
        "issues": [issue.to_dict() for issue in issues],
    }
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def _cell(value: str) -> str:
    return " ".join(value.split()).replace("|", "\\|")


def to_markdown(issues: Sequence[Issue], source: str, total_entries: int,
                notes: Sequence[str] = ()) -> str:
    counts = summarize(issues)
    lines = [
        "# Dialogue QA Report", "",
        f"- Source: `{source}`",
        f"- Entries: {total_entries}",
        f"- Errors: {counts['error']}",
        f"- Warnings: {counts['warning']}",
        f"- Info: {counts['info']}", "",
    ]
    if notes:
        lines += ["## Notes", ""] + [f"- {_cell(n)}" for n in notes] + [""]
    lines += ["## Issues", ""]
    if not issues:
        lines.append("No issues found.")
    else:
        lines += ["| Entry | Severity | Code | Message |",
                  "|---|---|---|---|"]
        lines += [
            f"| {_cell(i.entry_id)} | {i.severity.value} | {i.code} "
            f"| {_cell(i.message)} |"
            for i in issues
        ]
    return "\n".join(lines) + "\n"


def write_report(path: str | Path, issues: Sequence[Issue], source: str,
                 total_entries: int, notes: Sequence[str] = ()) -> None:
    path = Path(path)
    renderers = {".md": to_markdown, ".json": to_json}
    render = renderers.get(path.suffix.lower())
    if render is None:
        raise ValueError("report path must end in .md or .json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render(issues, source, total_entries, notes),
                    encoding="utf-8")
