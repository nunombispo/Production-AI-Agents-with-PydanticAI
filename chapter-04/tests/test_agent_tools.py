import pytest
from pydantic_ai import ModelMessage, ModelResponse, ToolCallPart, UsageLimits, models
from pydantic_ai.exceptions import UsageLimitExceeded
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_ai.models.test import TestModel

from agent import agent
from deps import Deps

# Never let a typo in a fixture or a missing override reach the real API.
models.ALLOW_MODEL_REQUESTS = False

ISSUE_TEXT = "Title: Segfault on deeply nested model\n\nBody: crashes past 200 levels."


class FakeGitHubClient:
    """Test double for GitHubClient. Same three methods, no network calls."""

    def __init__(self, search_results=None, repo_info=None, ci_run=None):
        self.search_results = search_results if search_results is not None else []
        self.repo_info = repo_info or {
            "description": "test repo",
            "language": "Python",
            "topics": [],
            "open_issues_count": 0,
        }
        self.ci_run = ci_run or {"status": "completed", "conclusion": "success"}
        self.search_calls: list[tuple[str, str]] = []

    def search_issues(self, repo: str, query: str, limit: int = 5) -> list[dict]:
        self.search_calls.append((repo, query))
        return self.search_results

    def get_repo_info(self, repo: str) -> dict:
        return self.repo_info

    def get_latest_ci_run(self, repo: str) -> dict:
        return self.ci_run


async def test_empty_lookup_still_produces_valid_classification():
    """The failure this chapter opens with: a tool that finds nothing does
    not stop the agent from returning a confidently valid classification.
    A validated `IssueClassification` is not evidence any tool ran."""
    fake_client = FakeGitHubClient(search_results=[])
    deps = Deps(github=fake_client, repo="you/triage-lab")

    with agent.override(model=TestModel()):
        result = await agent.run(ISSUE_TEXT, deps=deps)

    assert result.output.label in {
        "bug", "feature-request", "question", "duplicate", "spam",
    }
    assert fake_client.search_calls  # the tool ran...
    assert result.output.confidence >= 0.0  # ...but an empty result was enough


def call_lookup_then_classify_as_duplicate(
    messages: list[ModelMessage], info: AgentInfo
) -> ModelResponse:
    """FunctionModel stub: call `look_up_related_issues` once with the issue
    title, then classify as `duplicate` once the tool result comes back."""
    if len(messages) == 1:
        return ModelResponse(
            parts=[
                ToolCallPart(
                    "look_up_related_issues",
                    {"query": "Segfault on deeply nested model"},
                )
            ]
        )
    return ModelResponse(
        parts=[
            ToolCallPart(
                "final_result",
                {
                    "label": "duplicate",
                    "confidence": 0.92,
                    "rationale": "Matches closed issue #2 found via look_up_related_issues.",
                },
            )
        ]
    )


async def test_looks_up_related_issues_before_classifying():
    """Replace the GitHub client with a fake, replace the LLM with a
    deterministic stub, and assert the agent called the right tool with
    the right arguments before it produced a final classification."""
    fake_client = FakeGitHubClient(
        search_results=[
            {"number": 2, "title": "Segfault on deeply nested model", "state": "closed"}
        ]
    )
    deps = Deps(github=fake_client, repo="you/triage-lab")

    with agent.override(model=FunctionModel(call_lookup_then_classify_as_duplicate)):
        result = await agent.run(ISSUE_TEXT, deps=deps)

    assert fake_client.search_calls == [
        ("you/triage-lab", "Segfault on deeply nested model")
    ]
    assert result.output.label == "duplicate"
    assert result.output.confidence == 0.92


def call_fetch_repo_context_forever(
    messages: list[ModelMessage], info: AgentInfo
) -> ModelResponse:
    """FunctionModel stub simulating a model that never stops asking for
    more context — the runaway-loop failure the budget guards against."""
    return ModelResponse(parts=[ToolCallPart("fetch_repo_context", {})])


async def test_agent_respects_tool_call_budget():
    """A model stuck calling the same tool for more signal must not run
    forever. `UsageLimits(request_limit=...)` raises `UsageLimitExceeded`
    instead of letting the loop continue."""
    deps = Deps(github=FakeGitHubClient(), repo="you/triage-lab")

    with agent.override(model=FunctionModel(call_fetch_repo_context_forever)):
        with pytest.raises(UsageLimitExceeded):
            await agent.run(
                ISSUE_TEXT,
                deps=deps,
                usage_limits=UsageLimits(request_limit=3),
            )
