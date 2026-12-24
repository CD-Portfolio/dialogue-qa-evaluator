from pathlib import Path

import pytest

from dialogue_qa.checks import run_checks
from dialogue_qa.cli import main
from dialogue_qa.graph import check_graph
from dialogue_qa.loaders import LoadError, load_dialogue
from dialogue_qa.models import DialogueEntry

SAMPLE = Path(__file__).parents[1] / "examples" / "sample_graph.json"


def node(entry_id, **fields):
    return DialogueEntry(entry_id, "A", "Hi.", **fields)


def found(entries):
    return sorted((i.code, i.entry_id) for i in check_graph(entries))


def test_planted_errors_in_sample():
    issues = run_checks(load_dialogue(SAMPLE))
    assert sorted((i.code, i.entry_id) for i in issues) == [
        ("BROKEN_TRANSITION", "visit"),
        ("DEAD_END", "rumour"),
        ("UNREACHABLE_NODE", "secret"),
    ]
    assert main(["check", str(SAMPLE)]) == 1


def test_flat_file_has_no_graph_issues():
    assert found([node("a"), node("b")]) == []


def test_first_entry_is_default_start_and_cycles_end():
    entries = [node("a", next="b"), node("b", next="a"), node("c", end=True)]
    assert found(entries) == [("UNREACHABLE_NODE", "c")]


def test_csv_graph_fields(tmp_path):
    path = tmp_path / "g.csv"
    path.write_text("id,speaker,text,next,choices,end,start\n"
                    "a,A,Hi,,b;c,,true\nb,A,Yo,c,,,\nc,A,Bye,,,yes,\n",
                    encoding="utf-8")
    entries = load_dialogue(path)
    assert entries[0].targets == ("b", "c")
    assert entries[0].start and entries[2].end
    assert found(entries) == []


@pytest.mark.parametrize("field", [
    '"next": []', '"choices": 5', '"choices": [{"text": "x"}]', '"end": "maybe"',
])
def test_invalid_graph_fields(tmp_path, field):
    path = tmp_path / "bad.json"
    path.write_text(f'[{{"id": "a", "speaker": "A", "text": "Hi", {field}}}]',
                    encoding="utf-8")
    with pytest.raises(LoadError):
        load_dialogue(path)
