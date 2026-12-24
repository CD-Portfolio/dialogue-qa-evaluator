"""Command-line interface."""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from .checks import CheckConfig, run_checks
from .config import Config, load_config
from .evaluation import evaluate, format_result, load_expected
from .llm import DEFAULT_MODEL, review_entries
from .loaders import LoadError, load_dialogue, load_glossary
from .report import RENDERERS, summarize, write_report
from .server import serve


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="dialogue_qa",
                                     description="QA checks for dialogue files")
    commands = parser.add_subparsers(dest="command", required=True)

    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("input", help="dialogue .json or .csv file")
    shared.add_argument("--config", help="settings .toml or .json file")
    shared.add_argument("--glossary", help="glossary JSON file")
    shared.add_argument("--min-ratio", type=float)
    shared.add_argument("--max-ratio", type=float)

    check = commands.add_parser("check", parents=[shared],
                                help="check a JSON or CSV file")
    check.add_argument("--report", help="output .md, .json or .html file")
    check.add_argument("--format", choices=sorted(RENDERERS),
                       help="report format; printed if --report is not given")
    check.add_argument("--llm", action="store_true",
                       help="also review translations with local Ollama")
    check.add_argument("--model",
                       help=f"Ollama model (default: {DEFAULT_MODEL})")

    score = commands.add_parser("evaluate", parents=[shared],
                                help="measure checks against labelled issues")
    score.add_argument("expected", help="expected issues JSON file")

    web = commands.add_parser("serve", help="start the local web interface")
    web.add_argument("--port", type=int, default=8765)
    web.add_argument("--host", default="127.0.0.1",
                     help="address to bind (default: this computer only)")
    web.add_argument("--no-browser", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Exit codes: 0 no errors, 1 errors found, 2 could not run."""
    # Some Windows consoles cannot print every character.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")

    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "serve":
        return serve(args.host, args.port, not args.no_browser)
    checking = args.command == "check"
    if checking and args.report and not args.format:
        if Path(args.report).suffix.lower().lstrip(".") not in RENDERERS:
            parser.error("--report must end in .md, .json or .html")

    try:
        config = load_config(args.config) if args.config else Config()
        expected, labelled_glossary = (
            ([], None) if checking else load_expected(args.expected))
        entries = load_dialogue(args.input)
        glossary_path = args.glossary or config.glossary or labelled_glossary
        glossary = load_glossary(glossary_path) if glossary_path else {}
    except LoadError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    ratios = asdict(CheckConfig())
    for name in ("min_ratio", "max_ratio"):
        for value in (getattr(config, name), getattr(args, name)):
            if value is not None:
                ratios[name] = value  # the command line comes last and wins
    if not 0 <= ratios["min_ratio"] <= ratios["max_ratio"]:
        print("Error: need 0 <= min_ratio <= max_ratio", file=sys.stderr)
        return 2

    issues = run_checks(entries, glossary, CheckConfig(**ratios))
    notes: list[str] = []
    if checking and args.llm:
        model = args.model or config.model or DEFAULT_MODEL
        llm_issues, notes = review_entries(entries, model=model)
        issues += llm_issues
    issues = [i for i in issues if i.code not in config.disabled_checks]

    if not checking:
        print(format_result(evaluate(issues, expected)), end="")
        return 0

    counts = summarize(issues)
    if args.format and not args.report:
        text = RENDERERS[args.format](issues, args.input, len(entries), notes)
        if args.format == "json":
            text = json.dumps(json.loads(text), indent=2) + "\n"  # ASCII safe
        print(text, end="")
    else:
        for issue in issues:
            print(f"[{issue.severity.value.upper()}] {issue.entry_id} "
                  f"{issue.code}: {issue.message}")
        for note in notes:
            print(f"Note: {note}")
        print(f"{len(entries)} entries: {counts['error']} errors, "
              f"{counts['warning']} warnings, {counts['info']} info")

    if args.report:
        try:
            write_report(args.report, issues, args.input, len(entries), notes,
                         args.format)
        except OSError as exc:
            print(f"Error: cannot write report: {exc}", file=sys.stderr)
            return 2
    return 1 if counts["error"] else 0
