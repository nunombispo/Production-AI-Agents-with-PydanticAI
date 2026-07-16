from typing import Optional

import httpx


class GitHubClient:
    """Thin wrapper around the GitHub REST API used by the agent's tools.

    One instance per process, reused across tool calls within a run, closed
    when the caller shuts down — the same lifecycle as a database connection
    pool. Every method returns plain dicts, not the raw `httpx.Response`, so
    a test double only needs to match these three method signatures.
    """

    def __init__(self, token: Optional[str] = None, timeout: float = 10.0) -> None:
        headers = {"Accept": "application/vnd.github+json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        self._client = httpx.Client(
            base_url="https://api.github.com",
            headers=headers,
            timeout=timeout,
        )

    def search_issues(self, repo: str, query: str, limit: int = 5) -> list[dict]:
        """Search closed issues in `repo` whose title or body match `query`."""
        response = self._client.get(
            "/search/issues",
            params={
                "q": f"{query} repo:{repo} is:issue is:closed",
                "per_page": limit,
            },
        )
        response.raise_for_status()
        return response.json().get("items", [])

    def get_repo_info(self, repo: str) -> dict:
        """Fetch repository metadata: description, primary language, topics."""
        response = self._client.get(f"/repos/{repo}")
        response.raise_for_status()
        data = response.json()
        return {
            "description": data.get("description"),
            "language": data.get("language"),
            "topics": data.get("topics", []),
            "open_issues_count": data.get("open_issues_count"),
        }

    def get_latest_ci_run(self, repo: str) -> dict:
        """Fetch the status and conclusion of the most recent CI run."""
        response = self._client.get(
            f"/repos/{repo}/actions/runs",
            params={"per_page": 1},
        )
        response.raise_for_status()
        runs = response.json().get("workflow_runs", [])
        if not runs:
            return {"status": "unknown", "conclusion": None}
        latest = runs[0]
        return {"status": latest["status"], "conclusion": latest["conclusion"]}

    def close(self) -> None:
        self._client.close()
