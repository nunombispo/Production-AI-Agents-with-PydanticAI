import asyncio
import os
from datetime import datetime, timezone
from pathlib import Path

import httpx
from dotenv import load_dotenv
from pydantic_ai.exceptions import UsageLimitExceeded

load_dotenv()

from classify import run_agent_with_retry
from comment import format_comment, post_comment
from deps import Deps
from github_client import GitHubClient

REPO = os.getenv("GITHUB_REPO", "nunombispo/triage-lab")
TOKEN = os.environ["GITHUB_TOKEN"]
LAST_RUN_FILE = Path(".last_run")


def parse_github_ts(ts: str) -> datetime:
    if ts.endswith("Z"):
        ts = ts[:-1] + "+00:00"
    return datetime.fromisoformat(ts)


def read_since() -> str:
    if LAST_RUN_FILE.exists():
        return LAST_RUN_FILE.read_text().strip()
    return datetime.now(timezone.utc).replace(
        hour=0, minute=0, second=0, microsecond=0
    ).isoformat()


def write_since(ts: str) -> None:
    LAST_RUN_FILE.write_text(ts)


def fetch_new_issues(since: str) -> list[dict]:
    response = httpx.get(
        f"https://api.github.com/repos/{REPO}/issues",
        params={"state": "open", "since": since, "per_page": 100},
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {TOKEN}",
        },
        timeout=10.0,
    )
    response.raise_for_status()
    since_dt = parse_github_ts(since)
    return [
        i
        for i in response.json()
        if "pull_request" not in i
        and parse_github_ts(i["created_at"]) > since_dt
    ]


async def process_issue(issue: dict, deps: Deps) -> None:
    text = f"Title: {issue['title']}\n\nBody:\n{(issue['body'] or '')[:1500]}"
    try:
        result = await run_agent_with_retry(text, deps)
    except UsageLimitExceeded as e:
        print(f"  #{issue['number']} → tool-call budget exceeded ({e}), skipping comment")
        return
    comment_body = format_comment(result.output)
    post_comment(REPO, issue["number"], comment_body, TOKEN)
    print(f"  #{issue['number']} → {result.output.label} ({result.output.confidence:.0%})")


async def main() -> None:
    since = read_since()
    now = datetime.now(timezone.utc).isoformat()
    issues = fetch_new_issues(since)
    print(f"Found {len(issues)} new issue(s) since {since}")

    github = GitHubClient(token=TOKEN)
    deps = Deps(github=github, repo=REPO)
    try:
        for issue in issues:
            await process_issue(issue, deps)
    finally:
        github.close()
    write_since(now)


if __name__ == "__main__":
    asyncio.run(main())
