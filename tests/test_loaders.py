from pathlib import Path

import pytest

from dialogue_qa.loaders import LoadError, load_dialogue, load_glossary

EXAMPLES = Path(__file__).parents[1] / "examples"


def test_load_examples():
    assert len(load_dialogue(EXAMPLES / "sample_dialogue.json")) == 9
    csv_entries = load_dialogue(EXAMPLES / "sample_dialogue.csv")
    assert csv_entries[0].text == "Halt, {name}! Who goes there?"
    assert load_glossary(EXAMPLES / "glossary.json")["Elder"] == "Anciano"


def test_translation_is_optional_and_int_id_is_converted(tmp_path):
    path = tmp_path / "d.json"
    path.write_text('[{"id": 1, "speaker": "A", "text": "Hi"}]', encoding="utf-8")
    entry = load_dialogue(path)[0]
    assert entry.id == "1"
    assert entry.translation is None


@pytest.mark.parametrize("name,content", [
    ("bad.json", "{not json"),
    ("shape.json", '{"lines": []}'),
    ("field.json", '[{"id": "a", "text": "Hi"}]'),
    ("columns.csv", "id,text\na,Hi\n"),
    ("comma.csv", "id,speaker,text\na,A,Hi, there\n"),
    ("type.txt", "hello"),
])
def test_invalid_input(tmp_path, name, content):
    path = tmp_path / name
    path.write_text(content, encoding="utf-8")
    with pytest.raises(LoadError):
        load_dialogue(path)


def test_missing_file(tmp_path):
    with pytest.raises(LoadError):
        load_dialogue(tmp_path / "none.json")
