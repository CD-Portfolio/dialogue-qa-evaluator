import json
import sys
from pathlib import Path

import pytest

from dialogue_qa.cli import main
from dialogue_qa.config import load_config
from dialogue_qa.loaders import LoadError
from dialogue_qa.models import Issue, Severity
from dialogue_qa.report import to_html

EXAMPLES = Path(__file__).parents[1] / "examples"
SAMPLE = str(EXAMPLES / "sample_dialogue.json")


def test_html_is_escaped_and_standalone():
    page = to_html([Issue("<b>", Severity.ERROR, "X", "<script>x</script>")],
                   "d.json", 1)
    assert "&lt;b&gt;" in page and "<script>x" not in page
    assert "http://" not in page and "https://" not in page
    assert 'data-severity="error"' in page


@pytest.mark.parametrize("extra,name", [([], "r.html"),
                                        (["--format", "html"], "r.out")])
def test_html_report_from_cli(tmp_path, extra, name):
    path = tmp_path / name
    assert main(["check", SAMPLE, "--report", str(path), *extra]) == 1
    assert path.read_text(encoding="utf-8").startswith("<!doctype html>")


def test_format_prints_to_stdout(capsys):
    main(["check", SAMPLE, "--format", "json"])
    assert json.loads(capsys.readouterr().out)["total_entries"] == 9


def make_config(tmp_path, **data):
    path = tmp_path / "qa.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return str(path)


def test_disabled_checks_change_exit_code(tmp_path, capsys):
    config = make_config(tmp_path, disabled_checks=[
        "DUPLICATE_ID", "EMPTY_TEXT", "MISSING_VARIABLE", "UNKNOWN_VARIABLE"])
    assert main(["check", SAMPLE, "--config", config]) == 0
    assert "0 errors" in capsys.readouterr().out


def test_cli_overrides_config(tmp_path, capsys):
    config = make_config(tmp_path, max_ratio=100)
    main(["check", SAMPLE, "--config", config])
    assert "LENGTH_RATIO" not in capsys.readouterr().out
    main(["check", SAMPLE, "--config", config, "--max-ratio", "2"])
    assert "LENGTH_RATIO" in capsys.readouterr().out


@pytest.mark.parametrize("data", [
    {"typo": 1}, {"disabled_checks": ["NOPE"]}, {"min_ratio": "1"},
    {"min_ratio": 3, "max_ratio": 1},
])
def test_bad_config_exits_2(tmp_path, data):
    assert main(["check", SAMPLE, "--config", make_config(tmp_path, **data)]) == 2


def test_toml_example():
    pytest.importorskip("tomllib")
    config = load_config(EXAMPLES / "qa.example.toml")
    assert config.disabled_checks == {"DEAD_END"}
    assert config.glossary.exists()


@pytest.mark.skipif(sys.version_info >= (3, 11), reason="3.10 only")
def test_toml_on_310_is_explained():
    with pytest.raises(LoadError, match="3.11"):
        load_config(EXAMPLES / "qa.example.toml")
