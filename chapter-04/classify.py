import asyncio
import os

from dotenv import load_dotenv
from pydantic_ai import UsageLimits
from pydantic_ai.exceptions import ModelHTTPError, UsageLimitExceeded

load_dotenv()

from agent import agent
from deps import Deps
from fetch_issues import fetch_closed_issues
from github_client import GitHubClient

RETRYABLE_STATUS = {429, 502, 503, 504, 529}
MAX_ATTEMPTS = 5
TOOL_CALL_BUDGET = UsageLimits(request_limit=6)


async def run_agent_with_retry(prompt: str, deps: Deps):
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            return await agent.run(prompt, deps=deps, usage_limits=TOOL_CALL_BUDGET)
        except ModelHTTPError as e:
            if e.status_code not in RETRYABLE_STATUS or attempt == MAX_ATTEMPTS:
                raise
            wait = min(2**attempt, 60)
            print(
                f"  API {e.status_code} ({e.model_name}), retry in {wait}s "
                f"({attempt}/{MAX_ATTEMPTS})...",
                flush=True,
            )
            await asyncio.sleep(wait)


async def classify_issue(issue: dict, deps: Deps) -> dict:
    text = f"Title: {issue['title']}\n\nBody:\n{(issue['body'] or '')[:1500]}"
    base = {
        "number": issue["number"],
        "title": issue["title"],
        "human_labels": [label["name"] for label in issue["labels"]],
    }
    try:
        result = await run_agent_with_retry(text, deps)
    except UsageLimitExceeded as e:
        return {
            **base,
            "agent_label": "ESCALATED",
            "confidence": 0.0,
            "rationale": f"Exceeded tool-call budget: {e}",
            "tokens_input": 0,
            "tokens_output": 0,
        }
    usage = result.usage
    return {
        **base,
        "agent_label": result.output.label,
        "confidence": result.output.confidence,
        "rationale": result.output.rationale,
        "tokens_input": usage.input_tokens,
        "tokens_output": usage.output_tokens,
    }


async def main() -> None:
    token = os.getenv("GITHUB_TOKEN")
    repo = os.getenv("GITHUB_REPO", "nunombispo/triage-lab")
    issues = fetch_closed_issues(token=token)
    print(f"Fetched {len(issues)} issues\n")

    github = GitHubClient(token=token)
    deps = Deps(github=github, repo=repo)

    total_input = 0
    total_output = 0
    try:
        for issue in issues:
            r = await classify_issue(issue, deps)
            total_input += r["tokens_input"]
            total_output += r["tokens_output"]
            match = "✓" if r["agent_label"] in r["human_labels"] else "✗"
            print(
                f"{match} #{r['number']:5d}  {r['agent_label']:16s}  "
                f"({r['confidence']:.2f})  {r['title'][:55]}"
            )
    finally:
        github.close()

    # Sonnet 4.6 list prices: $3/MTok input, $15/MTok output
    cost = (total_input * 3.00 + total_output * 15.00) / 1_000_000
    print(f"\n{len(issues)} issues — {total_input + total_output:,} tokens — ${cost:.4f}")


if __name__ == "__main__":
    asyncio.run(main())
