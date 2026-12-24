from pathlib import Path

from dialogue_qa.cli import main
from dialogue_qa.evaluation import evaluate, format_result, load_expected
from dialogue_qa.loaders import load_dialogue
from dialogue_qa.models import Issue, Severity

EXAMPLES = Path(__file__).parents[1] / "examples"


def issue(entry_id, code):
    return Issue(entry_id, Severity.ERROR, code, "")


def test_scores():
    result = evaluate([issue("a", "X"), issue("b", "X")],
                      [("a", "X"), ("c", "X")])
    score = result.overall
    assert (score.tp, score.fp, score.fn) == (1, 1, 1)
    assert score.precision == score.recall == score.f1 == 0.5
    assert result.false_positives == [("b", "X")]
    assert result.false_negatives == [("c", "X")]


def test_repeated_issue_counts_once_per_label():
    score = evaluate([issue("a", "X")] * 2, [("a", "X")]).overall
    assert (score.tp, score.fp) == (1, 1)


def test_undefined_values():
    result = evaluate([], [])
    assert result.overall.precision is None
    assert "n/a" in format_result(result)


def test_dataset_and_command(capsys):
    assert len(load_dialogue(EXAMPLES / "eval_dialogue.json")) >= 40
    assert load_expected(EXAMPLES / "eval_expected.json")[1].exists()
    assert main(["evaluate", str(EXAMPLES / "eval_dialogue.json"),
                 str(EXAMPLES / "eval_expected.json")]) == 0
    assert "OVERALL" in capsys.readouterr().out
