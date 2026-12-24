"""Checks on the branching structure of a dialogue."""
from __future__ import annotations

from .models import DialogueEntry, Issue, Severity


def is_graph(entries: list[DialogueEntry]) -> bool:
    """Flat scripts have no branching fields and skip graph checks."""
    return any(e.targets or e.end or e.start for e in entries)


def check_graph(entries: list[DialogueEntry]) -> list[Issue]:
    if not is_graph(entries):
        return []

    # Duplicate ids are reported elsewhere; here their links are merged.
    links: dict[str, list[str]] = {}
    ends: set[str] = set()
    for entry in entries:
        links.setdefault(entry.id, []).extend(entry.targets)
        if entry.end:
            ends.add(entry.id)

    starts = [e.id for e in entries if e.start] or [entries[0].id]
    reached: set[str] = set()
    pending = list(starts)
    while pending:
        node = pending.pop()
        if node in links and node not in reached:
            reached.add(node)
            pending.extend(links[node])

    issues = []
    for node, targets in links.items():
        for target in dict.fromkeys(targets):
            if target not in links:
                issues.append(Issue(node, Severity.ERROR, "BROKEN_TRANSITION",
                                    f"links to missing id '{target}'"))
        if node not in reached:
            issues.append(Issue(node, Severity.WARNING, "UNREACHABLE_NODE",
                                "cannot be reached from any start entry"))
        if not targets and node not in ends:
            issues.append(Issue(node, Severity.WARNING, "DEAD_END",
                                "has no next or choices and is not marked end"))
    return issues
