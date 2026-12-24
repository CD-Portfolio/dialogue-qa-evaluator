import json
from pathlib import Path

import pytest

from dialogue_qa.checks import run_checks
from dialogue_qa.loaders import LoadError, load_dialogue

EXAMPLES = Path(__file__).parents[1] / "examples"


def codes(path):
    return [(i.entry_id, i.code) for i in run_checks(load_dialogue(path))]


def write(tmp_path, data, name="d.json"):
    path = tmp_path / name
    path.write_text(data if isinstance(data, str) else json.dumps(data),
                    encoding="utf-8")
    return path


def test_visualizer_sample():
    path = EXAMPLES / "sample_visualizer_export.json"
    assert load_dialogue(path)[0].start
    assert codes(path) == [("node_start", "BROKEN_TRANSITION"),
                           ("node_002", "DEAD_END")]


def test_localisation_sample():
    assert codes(EXAMPLES / "sample_localisation_export.json") == [
        ("l1", "MISSING_VARIABLE"), ("l2", "EMPTY_TRANSLATION")]


@pytest.mark.parametrize("field", ["next_id", "target"])
def test_single_target_aliases(tmp_path, field):
    item = {"node_id": "a", "speaker_name": "Guard", "text": "Hi",
            field: "b", "is_start": True, "is_end": False}
    entry = load_dialogue(write(tmp_path, [item]))[0]
    assert (entry.id, entry.speaker, entry.targets, entry.start) == (
        "a", "Guard", ("b",), True)


@pytest.mark.parametrize("field", ["targets", "children"])
def test_list_aliases(tmp_path, field):
    item = {"id": "a", "speaker": "A", "text": "Hi", "is_end": True,
            field: ["b", {"target": "c"}]}
    entry = load_dialogue(write(tmp_path, [item]))[0]
    assert entry.targets == ("b", "c") and entry.end


def test_csv_aliases(tmp_path):
    path = write(tmp_path, "node_id,speaker_name,original_text,translated_text\n"
                 "a,A,Hi,Hola\n", "d.csv")
    assert load_dialogue(path)[0].translation == "Hola"


@pytest.mark.parametrize("data", [
    [{"id": "a", "node_id": "b", "speaker": "A", "text": "x"}],
    {"entries": [], "nodes": []},
    {"start_node_id": "zz", "nodes": []},
])
def test_ambiguous_input_is_rejected(tmp_path, data):
    with pytest.raises(LoadError):
        load_dialogue(write(tmp_path, data))
