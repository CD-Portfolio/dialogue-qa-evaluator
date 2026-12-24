import json

import pytest

from dialogue_qa.models import Issue, Severity
from dialogue_qa.report import to_json, to_markdown, write_report

ISSUES = [Issue("a|1", Severity.ERROR, "EMPTY_TEXT", "source text is empty")]


def test_json_report():
    data = json.loads(to_json(ISSUES, "d.json", 1))
    assert data["summary"] == {"error": 1, "warning": 0, "info": 0}
    assert data["issues"][0]["severity"] == "error"


def test_markdown_escapes_pipes():
    assert "a\\|1" in to_markdown(ISSUES, "d.json", 1)


def test_empty_report():
    assert "No issues found." in to_markdown([], "d.json", 0)


def test_write_report(tmp_path):
    path = tmp_path / "out" / "report.md"
    write_report(path, ISSUES, "d.json", 1)
    assert path.read_text(encoding="utf-8").startswith("# Dialogue QA Report")
    with pytest.raises(ValueError):
        write_report(tmp_path / "report.txt", ISSUES, "d.json", 1)
