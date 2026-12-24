from pathlib import Path

from dialogue_qa import llm
from dialogue_qa.cli import main
from dialogue_qa.models import DialogueEntry

SAMPLE = str(Path(__file__).parents[1] / "examples" / "sample_dialogue.json")
ENTRY = DialogueEntry("a", "A", "Hello.", "Adiós.")


def offline(*args):
    raise llm.OllamaError("not running")


def test_llm_flags_entry(monkeypatch):
    monkeypatch.setattr(llm, "_generate",
                        lambda *args: '{"ok": false, "reason": "wrong"}')
    issues, _ = llm.review_entries([ENTRY])
    assert [(i.code, i.message) for i in issues] == [("LLM_REVIEW", "wrong")]


def test_llm_bad_reply_is_skipped(monkeypatch):
    monkeypatch.setattr(llm, "_generate", lambda *args: "not json")
    issues, notes = llm.review_entries([ENTRY])
    assert issues == []
    assert "Skipped 1" in notes[0]


def test_cli_survives_ollama_offline(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(llm, "_generate", offline)
    report = tmp_path / "r.json"
    assert main(["check", SAMPLE, "--llm", "--report", str(report)]) == 1
    assert report.exists()
    assert "not running" in capsys.readouterr().out


def test_cli_missing_input():
    assert main(["check", "missing.json"]) == 2
