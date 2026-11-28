"""Turns PR diffs into review findings using Claude."""
import json
import os
from dataclasses import dataclass

import anthropic

from .diff import commentable_lines, is_reviewable, number_patch

MODEL = os.environ.get("REVIEW_MODEL", "claude-sonnet-5-5")
MAX_PATCH_CHARS = 30_000
MARKER = "<!-- reviewbot -->"
ICONS = {"bug": "🐛", "security": "🔒", "performance": "⚡", "style": "🎨", "tests": "🧪"}

SYSTEM = """You are a meticulous senior engineer reviewing one file of a pull request.
Report only issues that matter:
- bug: logic errors, unhandled edge cases, off-by-one, null/None handling, race conditions, resource leaks
- security: injection, secrets, unsafe deserialization, missing auth checks
- performance: clear algorithmic or I/O problems
- style: readability or convention problems that a maintainer would actually ask to change
- tests: new behaviour or branches that clearly need a test

Rules:
- Comment only on lines shown with a line number in the diff. Cite that number exactly.
- Be specific and brief: say what is wrong, why, and how to fix it.
- Do not praise, summarise, or restate the code. Skip trivial nitpicks.
- At most 5 findings. If the change looks fine, return [].
- Reply with ONLY a JSON array, no prose, no code fences. Each item:
  {"line": int, "category": "bug|security|performance|style|tests",
   "severity": "high|medium|low", "message": str,
   "suggestion": str or null}
  "suggestion" is replacement code for that single line only, or null."""


@dataclass
class Finding:
    path: str
    line: int
    category: str
    severity: str
    message: str
    suggestion: str | None = None

    def render(self) -> str:
        icon = ICONS.get(self.category, "💬")
        text = f"{icon} **{self.category.title()}** ({self.severity})\n\n{self.message}"
        if self.suggestion and "\n" not in self.suggestion:
            text += f"\n\n```suggestion\n{self.suggestion}\n```"
        return f"{text}\n\n{MARKER}"


def _parse(text: str) -> list[dict]:
    start, end = text.find("["), text.rfind("]")
    if start == -1 or end == -1:
        return []
    try:
        data = json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        return []
    return [d for d in data if isinstance(d, dict)]


class Reviewer:
    def __init__(self, client: anthropic.Anthropic | None = None):
        self.client = client or anthropic.Anthropic()

    def review_file(self, pr: dict, file: dict) -> list[Finding]:
        path, patch = file["filename"], file.get("patch")
        if not patch or not is_reviewable(path) or file.get("status") == "removed":
            return []
        valid = commentable_lines(patch)
        numbered = number_patch(patch[:MAX_PATCH_CHARS])
        prompt = (f"PR title: {pr['title']}\nPR description: {(pr.get('body') or '')[:1500]}\n\n"
                  f"File: {path}\n\nDiff (new-file line numbers on the left):\n{numbered}")
        resp = self.client.messages.create(
            model=MODEL, max_tokens=2000, system=SYSTEM,
            messages=[{"role": "user", "content": prompt}],
        )
        text = "".join(b.text for b in resp.content if b.type == "text")

        findings = []
        for d in _parse(text):
            try:
                line = int(d["line"])
                message = str(d["message"]).strip()
            except (KeyError, TypeError, ValueError):
                continue
            if line not in valid or not message:   # drop hallucinated line numbers
                continue
            findings.append(Finding(
                path=path, line=line,
                category=str(d.get("category", "style")).lower(),
                severity=str(d.get("severity", "medium")).lower(),
                message=message, suggestion=d.get("suggestion"),
            ))
        return findings
