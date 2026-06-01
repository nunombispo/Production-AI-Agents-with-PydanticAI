import asyncio
import os

from dotenv import load_dotenv
from pydantic_ai.exceptions import ModelHTTPError

load_dotenv()

from agent import agent
from fetch_issues import fetch_closed_issues

RETRYABLE_STATUS = {429, 502, 503, 504, 529}
MAX_ATTEMPTS = 5


async def run_agent_with_retry(prompt: str):
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            return await agent.run(prompt)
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


async def classify_issue(issue: dict) -> dict:
    text = f"Title: {issue['title']}\n\nBody:\n{(issue['body'] or '')[:1500]}"
    result = await run_agent_with_retry(text)
    usage = result.usage
    return {
        "number": issue["number"],
        "title": issue["title"],
        "human_labels": [label["name"] for label in issue["labels"]],
        "agent_label": result.output.label,
        "confidence": result.output.confidence,
        "rationale": result.output.rationale,
        "tokens_input": usage.input_tokens,
        "tokens_output": usage.output_tokens,
    }


async def main() -> None:
    token = os.getenv("GITHUB_TOKEN")
    issues = fetch_closed_issues(token=token)
    print(f"Fetched {len(issues)} issues\n")

    total_input = 0
    total_output = 0
    for issue in issues:
        r = await classify_issue(issue)
        total_input += r["tokens_input"]
        total_output += r["tokens_output"]
        match = "✓" if r["agent_label"] in r["human_labels"] else "✗"
        print(
            f"{match} #{r['number']:5d}  {r['agent_label']:16s}  "
            f"({r['confidence']:.2f})  {r['title'][:55]}"
        )

    # Sonnet 4.6 list prices: $3/MTok input, $15/MTok output
    cost = (total_input * 3.00 + total_output * 15.00) / 1_000_000
    print(f"\n{len(issues)} issues — {total_input + total_output:,} tokens — ${cost:.4f}")


if __name__ == "__main__":
    asyncio.run(main())
