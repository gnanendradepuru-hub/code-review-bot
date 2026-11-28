"""Helpers for working with unified-diff patches returned by the GitHub API."""
import re

HUNK_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")


def commentable_lines(patch: str) -> set[int]:
    """Right-side (new file) line numbers GitHub will accept inline comments on."""
    lines: set[int] = set()
    new = None
    for raw in patch.splitlines():
        m = HUNK_RE.match(raw)
        if m:
            new = int(m.group(1))
            continue
        if new is None or raw.startswith("\\"):
            continue
        if raw.startswith("-"):
            continue
        lines.add(new)
        new += 1
    return lines


def number_patch(patch: str) -> str:
    """Prefix each visible line with its new-file line number so the model can cite it."""
    out: list[str] = []
    new = None
    for raw in patch.splitlines():
        m = HUNK_RE.match(raw)
        if m:
            new = int(m.group(1))
            out.append(raw)
            continue
        if new is None or raw.startswith("\\"):
            continue
        if raw.startswith("-"):
            out.append(f"      | {raw}")
        else:
            out.append(f"{new:>5} | {raw}")
            new += 1
    return "\n".join(out)


TEST_HINTS = ("test", "tests", "spec", "__tests__")
CODE_EXTS = (".py", ".js", ".jsx", ".ts", ".tsx", ".java", ".go", ".rb", ".rs",
             ".kt", ".cs", ".php", ".c", ".cpp", ".swift")
SKIP_SUFFIXES = (".lock", ".min.js", ".min.css", ".svg", ".png", ".jpg", ".gif",
                 ".pdf", ".map", "package-lock.json", "yarn.lock", "poetry.lock")


def is_test_file(path: str) -> bool:
    p = path.lower()
    name = p.rsplit("/", 1)[-1]
    parts = p.split("/")
    return (
        any(part in TEST_HINTS for part in parts[:-1])
        or name.startswith("test_")
        or ".test." in name
        or ".spec." in name
        or name.endswith(("_test.py", "_test.go", "test.java", "tests.java"))
    )


def is_reviewable(path: str) -> bool:
    return not path.lower().endswith(SKIP_SUFFIXES)


def missing_tests(files: list[dict]) -> list[str]:
    """Source files changed with no test file touched anywhere in the PR."""
    changed = [f for f in files if f.get("status") != "removed"]
    if any(is_test_file(f["filename"]) for f in changed):
        return []
    return [
        f["filename"] for f in changed
        if f["filename"].lower().endswith(CODE_EXTS) and f.get("additions", 0) >= 5
    ]
