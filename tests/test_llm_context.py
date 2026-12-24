import json

from dialogue_qa import llm
from dialogue_qa.models import DialogueEntry


class FakeClient:
    def __init__(self):
        self.prompts = []

    def __call__(self, prompt, model, base_url, timeout):
        self.prompts.append(prompt)
        return '{"ok": true, "reason": ""}'

    def context(self, index):
        line = next(x for x in self.prompts[index].splitlines()
                    if x.startswith("Data: "))
        data = json.loads(line.removeprefix("Data: "))
        return ([e["source"] for e in data["previous_lines"]],
                [e["source"] for e in data["next_lines"]])


def entry(entry_id, **fields):
    return DialogueEntry(entry_id, "A", entry_id, "x", **fields)


def test_context_follows_file_order():
    client = FakeClient()
    llm.review_entries([entry("a"), entry("b"), entry("c")], client=client)
    assert [client.context(i) for i in range(3)] == [
        ([], ["b"]), (["a"], ["c"]), (["b"], [])]


def test_context_follows_graph_links():
    client = FakeClient()
    entries = [entry("a", choices=("c",)), entry("b", end=True),
               entry("c", next="b")]
    llm.review_entries(entries, client=client)
    assert client.context(0) == ([], ["c"])
    assert client.context(2) == (["a"], ["b"])


def test_failing_client_is_reported_not_raised():
    def offline(*args):
        raise llm.OllamaError("not running")

    issues, notes = llm.review_entries([entry("a")], client=offline)
    assert issues == []
    assert "not running" in notes[0]
