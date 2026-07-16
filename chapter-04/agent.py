from dotenv import load_dotenv
from pydantic_ai import Agent, RunContext

from deps import Deps
from models import IssueClassification

load_dotenv()

SYSTEM_PROMPT = """You are an open-source issue classifier. Given a GitHub issue \
title and body, classify it into exactly one of these categories:

- bug: reports unexpected behavior or a clear defect
- feature-request: asks for new functionality or a change in behavior
- question: asks how to do something or seeks clarification
- duplicate: the same issue already exists (use only when certain)
- spam: irrelevant, automated, or off-topic content

Before deciding `duplicate`, call `look_up_related_issues` with the issue's \
title to check whether a closed issue already covers it. Call `fetch_repo_context` \
if the project's primary language or topics would change how you read the report. \
Call `check_ci_status` only if the report claims a build or test failure.

Return your confidence as a float between 0.0 and 1.0. Return your rationale \
in one or two sentences explaining what signals drove the classification, \
including which tools (if any) you used and what they returned."""

agent = Agent(
    "anthropic:claude-sonnet-4-6",
    deps_type=Deps,
    output_type=IssueClassification,
    system_prompt=SYSTEM_PROMPT,
    defer_model_check=True,
)


@agent.tool
def look_up_related_issues(ctx: RunContext[Deps], query: str) -> list[dict]:
    """Search closed issues in the repository for ones with similar wording."""
    results = ctx.deps.github.search_issues(ctx.deps.repo, query)
    return [
        {"number": r["number"], "title": r["title"], "state": r["state"]}
        for r in results
    ]


@agent.tool
def fetch_repo_context(ctx: RunContext[Deps]) -> dict:
    """Fetch repository metadata: description, primary language, topics."""
    return ctx.deps.github.get_repo_info(ctx.deps.repo)


@agent.tool
def check_ci_status(ctx: RunContext[Deps]) -> dict:
    """Check the status and conclusion of the most recent CI run."""
    return ctx.deps.github.get_latest_ci_run(ctx.deps.repo)
