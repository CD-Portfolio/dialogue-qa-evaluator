from collections import Counter
from pathlib import Path

import pytest

from dialogue_qa.checks import run_checks
from dialogue_qa.loaders import load_dialogue, load_glossary
from dialogue_qa.models import DialogueEntry

EXAMPLES = Path(__file__).parents[1] / "examples"


def codes(text, translation, glossary=None):
    entry = DialogueEntry("a", "A", text, translation)
    return [i.code for i in run_checks([entry], glossary)]


@pytest.mark.parametrize("text,translation,expected", [
    ("", "Hola", ["EMPTY_TEXT"]),
    ("Hello.", "", ["EMPTY_TRANSLATION"]),
    ("Hi {name}", "Hola", ["MISSING_VARIABLE"]),
    ("Hi", "Hola {name}", ["UNKNOWN_VARIABLE"]),
    ("This is a long line", "No", ["LENGTH_RATIO"]),
    ("Really?", "Sí.", ["PUNCTUATION_MISMATCH"]),
    ("Wait...", "Espera…", []),
    ('He said "Go!"', "Dijo «¡Ve!»", []),
    ("Hello.", None, []),
])
def test_single_rules(text, translation, expected):
    assert codes(text, translation) == expected


def test_glossary_matches_whole_words_only():
    glossary = {"Elder": "Anciano"}
    assert codes("The elder.", "El sabio.", glossary) == ["GLOSSARY_TERM"]
    assert codes("The elderberry.", "El saúco.", glossary) == []


def test_planted_errors_in_example():
    issues = run_checks(load_dialogue(EXAMPLES / "sample_dialogue.json"),
                        load_glossary(EXAMPLES / "glossary.json"))
    assert Counter(i.code for i in issues) == {
        "DUPLICATE_ID": 1, "EMPTY_TEXT": 1, "EMPTY_TRANSLATION": 1,
        "MISSING_VARIABLE": 2, "UNKNOWN_VARIABLE": 1, "LENGTH_RATIO": 1,
        "GLOSSARY_TERM": 1, "PUNCTUATION_MISMATCH": 1,
    }


def test_repeated_placeholder_count_must_match():
    assert codes("{name}, listen, {name}.", "{name}, escucha.") == ["MISSING_VARIABLE"]
    assert codes("{name}, listen.", "{name}, escucha, {name}.") == ["UNKNOWN_VARIABLE"]
    assert codes("{name}, listen, {name}.", "{name}, escucha, {name}.") == []
