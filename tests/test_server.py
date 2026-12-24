import http.client
import json
import threading
from pathlib import Path

import pytest

from dialogue_qa import server
from dialogue_qa.cli import main

EXAMPLES = Path(__file__).parents[1] / "examples"


@pytest.fixture(scope="module")
def port():
    httpd = server.create_server(port=0)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield httpd.server_address[1]
    httpd.shutdown()
    httpd.server_close()


def request(port, method, path, body=None, headers=None):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    connection.request(method, path, body, headers or {})
    response = connection.getresponse()
    data = response.read()
    connection.close()
    return response, data


def post(port, payload, content_type="application/json"):
    response, data = request(port, "POST", "/api/check", json.dumps(payload),
                             {"Content-Type": content_type})
    return response.status, json.loads(data)


def test_page_is_standalone_with_security_headers(port):
    response, data = request(port, "GET", "/")
    page = data.decode("utf-8")
    assert response.status == 200
    assert "<title>Dialogue QA Evaluator</title>" in page
    assert "http://" not in page and "https://" not in page
    assert "innerHTML" not in page
    assert "default-src 'none'" in response.getheader("Content-Security-Policy")


def test_sample_endpoint_and_check(port):
    response, data = request(port, "GET", "/api/sample")
    assert response.status == 200
    status, result = post(port, json.loads(data))
    assert status == 200
    assert result["summary"] == {"error": 5, "warning": 4, "info": 0}
    assert set(result["reports"]) == {"json", "md", "html"}


def test_bundled_sample_matches_examples():
    for bundled, example in (("sample_dialogue.json", "sample_dialogue.json"),
                             ("sample_glossary.json", "glossary.json")):
        assert ((server.STATIC / bundled).read_text(encoding="utf-8")
                == (EXAMPLES / example).read_text(encoding="utf-8"))


def test_csv_options_and_escaping():
    result = server.check({
        "filename": "../../<x>.csv",
        "dialogue": "id,speaker,text,translation\n<img>,A,Hi {n},Hola\n",
        "disabled_checks": ["PUNCTUATION_MISMATCH"],
    })
    assert [i["code"] for i in result["issues"]] == ["MISSING_VARIABLE"]
    page = result["reports"]["html"]
    assert "&lt;img&gt;" in page and "<img>" not in page
    assert "../" not in page


@pytest.mark.parametrize("payload", [
    [], {"dialogue": ""}, {"dialogue": "{bad"}, {"dialogue": 5},
    {"dialogue": "[]", "glossary": "[1]"},
    {"dialogue": "[]", "min_ratio": "x"},
    {"dialogue": "[]", "min_ratio": 3, "max_ratio": 1},
    {"dialogue": "[]", "disabled_checks": ["NOPE"]},
    {"dialogue": "[]", "disabled_checks": [{}]},
])
def test_invalid_input(port, payload):
    status, result = post(port, payload)
    assert status == 400
    assert result["error"]


def test_load_errors_hide_temporary_paths():
    with pytest.raises(server.RequestError) as error:
        server.check({"dialogue": "{bad"})
    assert "the dialogue file" in str(error.value)


def test_llm_uses_requested_model(monkeypatch):
    seen = {}

    def fake(entries, model):
        seen["model"] = model
        return [], ["offline"]

    monkeypatch.setattr(server, "review_entries", fake)
    result = server.check({"dialogue": "[]", "llm": True, "model": "tiny"})
    assert seen == {"model": "tiny"} and result["notes"] == ["offline"]


def test_upload_limit(monkeypatch, port):
    monkeypatch.setattr(server, "MAX_UPLOAD", 10)
    assert post(port, {"dialogue": "x" * 11})[0] == 413
    monkeypatch.setattr(server, "MAX_BODY", 5)
    assert post(port, {"dialogue": "[]"})[0] == 413


def test_other_content_types_and_hosts_are_refused(port):
    assert post(port, {"dialogue": "[]"}, "text/plain")[0] == 415
    response, _ = request(port, "GET", "/", headers={"Host": "evil.example"})
    assert response.status == 403
    assert request(port, "GET", "/../cli.py")[0].status == 404


def test_serve_command_options(monkeypatch):
    calls = []
    monkeypatch.setattr("dialogue_qa.cli.serve",
                        lambda *args: calls.append(args) or 0)
    assert main(["serve"]) == 0
    assert main(["serve", "--port", "9000", "--no-browser"]) == 0
    assert calls == [("127.0.0.1", 8765, True), ("127.0.0.1", 9000, False)]


def test_busy_port_exits_2(port):
    assert server.serve("127.0.0.1", 70000, False) == 2
