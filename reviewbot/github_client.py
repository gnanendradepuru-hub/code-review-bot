"""Thin GitHub REST client — only what the bot needs."""
import requests

API = "https://api.github.com"


class GitHub:
    def __init__(self, token: str):
        self.s = requests.Session()
        self.s.headers.update({
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        })

    def _get_all(self, url: str) -> list[dict]:
        items, page = [], 1
        while True:
            r = self.s.get(url, params={"per_page": 100, "page": page}, timeout=30)
            r.raise_for_status()
            batch = r.json()
            items += batch
            if len(batch) < 100:
                return items
            page += 1

    def get_pr(self, repo: str, number: int) -> dict:
        r = self.s.get(f"{API}/repos/{repo}/pulls/{number}", timeout=30)
        r.raise_for_status()
        return r.json()

    def get_files(self, repo: str, number: int) -> list[dict]:
        return self._get_all(f"{API}/repos/{repo}/pulls/{number}/files")

    def get_review_comments(self, repo: str, number: int) -> list[dict]:
        return self._get_all(f"{API}/repos/{repo}/pulls/{number}/comments")

    def post_review(self, repo: str, number: int, sha: str, body: str,
                    comments: list[dict]) -> None:
        payload = {"commit_id": sha, "body": body, "event": "COMMENT", "comments": comments}
        url = f"{API}/repos/{repo}/pulls/{number}/reviews"
        r = self.s.post(url, json=payload, timeout=30)
        if r.status_code == 422 and comments:
            # An inline position was rejected; fold everything into the summary instead.
            folded = body + "\n\n" + "\n\n".join(
                f"**`{c['path']}:{c['line']}`**\n{c['body']}" for c in comments)
            r = self.s.post(url, json={"commit_id": sha, "body": folded, "event": "COMMENT"},
                            timeout=30)
        r.raise_for_status()
