"""Command-line interface."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .checks import CheckConfig, run_checks
from .llm import DEFAULT_MODEL, review_entries
from .loaders import LoadError, load_dialogue, load_glossary
from .report import summarize, write_report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="dialogue_qa",
                                     description="QA checks for dialogue files")
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check", help="check a JSON or CSV file")
    check.add_argument("input", help="dialogue .json or .csv file")
    check.add_argument("--glossary", help="glossary JSON file")
    check.add_argument("--report", help="output path ending in .md or .json")
    check.add_argument("--min-ratio", type=float, default=0.5)
    check.add_argument("--max-ratio", type=float, default=2.0)
    check.add_argument("--llm", action="store_true",
                       help="also review translations with local Ollama")
    check.add_argument("--model", default=DEFAULT_MODEL,
                       help=f"Ollama model (default: {DEFAULT_MODEL})")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Exit codes: 0 no errors, 1 errors found, 2 could not run."""
    # Some Windows consoles cannot print every character.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")

    parser = build_parser()
    args = parser.parse_args(argv)
    if args.report and Path(args.report).suffix.lower() not in (".md", ".json"):
        parser.error("--report must end in .md or .json")

    try:
        entries = load_dialogue(args.input)
        glossary = load_glossary(args.glossary) if args.glossary else {}
    except LoadError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    config = CheckConfig(min_ratio=args.min_ratio, max_ratio=args.max_ratio)
    issues = run_checks(entries, glossary, config)
    notes: list[str] = []
    if args.llm:
        llm_issues, notes = review_entries(entries, model=args.model)
        issues += llm_issues

    for issue in issues:
        print(f"[{issue.severity.value.upper()}] {issue.entry_id} "
              f"{issue.code}: {issue.message}")
    for note in notes:
        print(f"Note: {note}")
    counts = summarize(issues)
    print(f"{len(entries)} entries: {counts['error']} errors, "
          f"{counts['warning']} warnings, {counts['info']} info")

    if args.report:
        try:
            write_report(args.report, issues, args.input, len(entries), notes)
        except OSError as exc:
            print(f"Error: cannot write report: {exc}", file=sys.stderr)
            return 2
    return 1 if counts["error"] else 0
