"""Usage: python -m reviewbot.cli owner/repo 123 [--dry-run]"""
import argparse
import os
import sys

from .diff import missing_tests
from .github_client import GitHub
from .reviewer import MARKER, Reviewer

SEV_ORDER = {"high": 0, "medium": 1, "low": 2}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("repo", help="owner/name")
    ap.add_argument("pr", type=int)
    ap.add_argument("--dry-run", action="store_true", help="print instead of posting")
    ap.add_argument("--max-comments", type=int, default=20)
    args = ap.parse_args()

    gh = GitHub(os.environ["GITHUB_TOKEN"])
    pr = gh.get_pr(args.repo, args.pr)
    files = gh.get_files(args.repo, args.pr)

    already = {(c["path"], c.get("line")) for c in gh.get_review_comments(args.repo, args.pr)
               if MARKER in c["body"]}

    reviewer = Reviewer()
    findings = []
    for f in files:
        try:
            findings += reviewer.review_file(pr, f)
        except Exception as e:  # one bad file shouldn't sink the whole review
            print(f"skip {f['filename']}: {e}", file=sys.stderr)

    findings = [f for f in findings if (f.path, f.line) not in already]
    findings.sort(key=lambda f: SEV_ORDER.get(f.severity, 3))
    findings = findings[: args.max_comments]

    untested = missing_tests(files)
    body = f"🤖 **Automated review** — {len(findings)} inline comment(s)."
    if untested:
        body += ("\n\n🧪 No test files were changed, but these source files gained code:\n"
                 + "\n".join(f"- `{p}`" for p in untested))
    body += "\n\n_AI-generated; verify before acting._\n" + MARKER

    comments = [{"path": f.path, "line": f.line, "side": "RIGHT", "body": f.render()}
                for f in findings]

    if args.dry_run:
        print(body)
        for c in comments:
            print(f"\n--- {c['path']}:{c['line']}\n{c['body']}")
        return 0
    if not comments and not untested:
        print("Nothing to report.")
        return 0
    gh.post_review(args.repo, args.pr, pr["head"]["sha"], body, comments)
    print(f"Posted {len(comments)} comment(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
