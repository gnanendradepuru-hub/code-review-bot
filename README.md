# AI Code Review Bot

A bot that connects to the GitHub API, reads a pull request diff, and leaves inline review
comments flagging **bugs, security issues, performance problems, style issues, and missing tests**,
powered by Claude.

## Features
- Reviews every changed file and posts **one** GitHub review (no notification spam)
- Inline comments anchored to exact diff lines, with one-click `suggestion` blocks for single-line fixes
- **Hallucination guard:** findings that cite lines outside the diff are discarded
- **Missing-test detector:** flags PRs that add source code but touch no test files
- **Idempotent:** re-runs skip lines the bot already commented on
- Skips lockfiles, minified files, images, and deleted files
- Falls back to a summary comment if GitHub rejects an inline position
- `--dry-run` mode to preview before posting

## Architecture
```
GitHub PR ──► github_client.py ──► diff.py ──► reviewer.py (Claude) ──► cli.py ──► GitHub review
              (files + patches)   (line map)   (JSON findings,           (rank, dedupe,
                                               validated)                 post)
```

| File | Role |
|---|---|
| `reviewbot/github_client.py` | REST calls: PR, files, existing comments, post review |
| `reviewbot/diff.py` | Patch parsing, line numbering, test-file heuristics |
| `reviewbot/reviewer.py` | Prompt, model call, JSON parsing, line validation |
| `reviewbot/cli.py` | Orchestration and CLI |

## Setup
```bash
git clone https://github.com/gnanendradepuru-hub/ai-code-review-bot.git
cd ai-code-review-bot
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # then fill in your keys
export $(grep -v '^#' .env | xargs)
```

- `GITHUB_TOKEN`: a personal access token with **pull requests: read & write** on the target repo
- `ANTHROPIC_API_KEY`: from console.anthropic.com

## Usage
```bash
python -m reviewbot.cli owner/repo 123 --dry-run   # preview in terminal
python -m reviewbot.cli owner/repo 123             # post the review
python -m reviewbot.cli owner/repo 123 --max-comments 10
```

## Run automatically on every PR (GitHub Actions)
1. In your repo: **Settings → Secrets and variables → Actions → New repository secret**, add `ANTHROPIC_API_KEY`.
2. Make sure the bot's code is in that repo (or vendor it in), and keep `.github/workflows/review.yml`.
3. Open a PR. The bot posts its review within a minute.

Limitations: PRs from forks don't receive repo secrets, so the Action won't run for them by default.

## Configuration
| Variable | Default | Purpose |
|---|---|---|
| `REVIEW_MODEL` | `claude-sonnet-5-5` | Model used for reviews |
| `--max-comments` | 20 | Cap on inline comments per run |

## Tests
```bash
pytest -q
```
The model is mocked in tests, so no API key is needed.

## Known limitations
- Files are reviewed independently, so cross-file bugs can be missed
- Large patches are truncated at 30k characters
- LLM output can be wrong: treat comments as suggestions, not verdicts

## Roadmap
- [ ] Include repo conventions (CONTRIBUTING, lint config) as context
- [ ] Feed linter / test output into the prompt
- [ ] FastAPI webhook server for instant reviews outside CI
- [ ] Evaluation set of PRs with known bugs (precision/recall)

## License
MIT
