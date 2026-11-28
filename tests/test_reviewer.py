from types import SimpleNamespace

from reviewbot.reviewer import Reviewer, _parse

PATCH = "@@ -1,2 +1,3 @@\n a = 1\n+b = a / 0\n c = 3"
PR = {"title": "Add b", "body": ""}
FILE = {"filename": "app.py", "status": "modified", "patch": PATCH}


class FakeClient:
    def __init__(self, text):
        self.messages = self
        self.text = text

    def create(self, **kwargs):
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=self.text)])


def run(text, file=FILE):
    return Reviewer(FakeClient(text)).review_file(PR, file)


def test_valid_finding_kept():
    out = run('[{"line": 2, "category": "bug", "severity": "high", "message": "Division by zero", "suggestion": null}]')
    assert len(out) == 1 and out[0].line == 2 and out[0].category == "bug"
    assert "<!-- reviewbot -->" in out[0].render()


def test_line_outside_diff_dropped():
    assert run('[{"line": 99, "category": "bug", "severity": "high", "message": "x"}]') == []


def test_malformed_json_returns_empty():
    assert run("not json at all") == []
    assert _parse('Here you go: [{"line": 1}] done') == [{"line": 1}]


def test_fenced_json_is_parsed():
    out = run('```json\n[{"line": 3, "message": "Check", "category": "style"}]\n```')
    assert len(out) == 1 and out[0].line == 3


def test_skips_lockfiles_and_missing_patch():
    assert run("[]", {"filename": "poetry.lock", "status": "modified", "patch": PATCH}) == []
    assert run("[]", {"filename": "big.bin", "status": "modified"}) == []
    assert run("[]", {"filename": "old.py", "status": "removed", "patch": PATCH}) == []


def test_multiline_suggestion_not_rendered_as_suggestion_block():
    out = run('[{"line": 2, "category": "bug", "severity": "low", "message": "m", "suggestion": "a\\nb"}]')
    assert "```suggestion" not in out[0].render()
