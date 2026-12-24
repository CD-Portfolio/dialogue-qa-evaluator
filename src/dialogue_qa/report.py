"""Render results as Markdown, JSON or HTML."""
from __future__ import annotations

import html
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


_STYLE = """body{font:16px/1.5 system-ui,sans-serif;max-width:60rem;margin:2rem auto;padding:0 1rem;color:#222}
table{border-collapse:collapse;width:100%}th,td{border:1px solid #ccc;padding:.4rem .6rem;text-align:left;vertical-align:top;overflow-wrap:anywhere}
label{margin-right:1rem}.error{color:#a40000}.warning{color:#7a4f00}.info{color:#1f4e8c}"""
_SCRIPT = """document.querySelectorAll('input[data-severity]').forEach(function(box){
box.addEventListener('change',function(){
document.querySelectorAll('tr[data-severity="'+box.dataset.severity+'"]').forEach(function(row){row.hidden=!box.checked;});});});"""


def to_html(issues: Sequence[Issue], source: str, total_entries: int,
            notes: Sequence[str] = ()) -> str:
    """A standalone page: no external assets, all values escaped."""
    esc = html.escape
    counts = summarize(issues)
    filters = "".join(
        f'<label><input type="checkbox" checked autocomplete="off" '
        f'data-severity="{s}"> {s} ({n})</label>'
        for s, n in counts.items())
    rows = "".join(
        f'<tr data-severity="{i.severity.value}"><td>{esc(i.entry_id)}</td>'
        f'<td class="{i.severity.value}">{i.severity.value}</td>'
        f"<td>{esc(i.code)}</td><td>{esc(i.message)}</td></tr>\n"
        for i in issues)
    table = ("<table><thead><tr><th>Entry</th><th>Severity</th><th>Code</th>"
             f"<th>Message</th></tr></thead><tbody>\n{rows}</tbody></table>"
             if issues else "<p>No issues found.</p>")
    note_list = "".join(f"<p>{esc(n)}</p>" for n in notes)
    return (
        '<!doctype html>\n<html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>Dialogue QA Report</title><style>{_STYLE}</style></head><body>"
        f"<h1>Dialogue QA Report</h1><p>Source: {esc(source)}<br>"
        f"Entries: {total_entries}<br>Issues: {len(issues)}</p>{note_list}"
        f"<p>{filters}</p>\n{table}<script>{_SCRIPT}</script></body></html>\n")


RENDERERS = {"md": to_markdown, "json": to_json, "html": to_html}


def write_report(path: str | Path, issues: Sequence[Issue], source: str,
                 total_entries: int, notes: Sequence[str] = (),
                 fmt: str | None = None) -> None:
    path = Path(path)
    render = RENDERERS.get(fmt or path.suffix.lower().lstrip("."))
    if render is None:
        raise ValueError("report path must end in .md, .json or .html")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render(issues, source, total_entries, notes),
                    encoding="utf-8")
