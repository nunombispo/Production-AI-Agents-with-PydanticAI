# Production AI Agents with PydanticAI

Companion code for *Production AI Agents with PydanticAI*. Each chapter is a self-contained [uv](https://docs.astral.sh/uv/) project that builds a GitHub issue triage agent with [Pydantic AI](https://ai.pydantic.dev/), starting with a batch classifier and growing into a tool-using, tested automation.

## Quick Start

Run the chapter 2 batch classifier first:

```bash
cd chapter-02
cp .env.example .env
# Edit .env and add ANTHROPIC_API_KEY
uv sync
uv run python classify.py
```

When you are ready for live triage, move to `chapter-03` and `chapter-04`.

## Prerequisites

- Python 3.10+ (chapters pin 3.12 via `.python-version`)
- [uv](https://docs.astral.sh/uv/getting-started/installation/)
- An [Anthropic API key](https://console.anthropic.com/)
- A GitHub personal access token with `repo` scope (required for chapter 3; optional but recommended for chapter 2 to raise rate limits)

## Repository layout

| Path | Description |
|------|-------------|
| `chapter-02/` | Batch evaluation: classify closed issues and compare agent labels to human labels |
| `chapter-03/` | Live triage: poll for new open issues and post automated comments via the GitHub API |
| `chapter-04/` | Tool-using agent: add GitHub tools, dependency injection, and tests |

Copy `.env.example` to `.env` in the chapter you are working on. `.env` files are gitignored; never commit API keys or tokens.

## Setup

From a chapter directory:

```bash
cd chapter-02   # or chapter-03
cp .env.example .env
# Edit .env with your keys and repo
uv sync
```

### Environment variables

| Variable | Required | Description |
|----------|----------|-------------|
| `ANTHROPIC_API_KEY` | Yes | Anthropic API key for the classifier agent |
| `GITHUB_REPO` | Optional in Chapter 2, required in Chapters 3-4 | Target repo as `owner/name` |
| `GITHUB_TOKEN` | Optional in Chapter 2, required in Chapters 3-4 | GitHub token for fetching issues, posting comments, and agent tools |

For the live-triage chapters, fork [triage-lab](https://github.com/nunombispo/triage-lab), seed it with fixture issues, and set `GITHUB_REPO` to your fork.

## Chapter 2 — batch evaluation

Fetches up to 50 closed issues, classifies each with Claude, plus an estimated API cost.

```bash
cd chapter-02
uv run python classify.py
```

`GITHUB_TOKEN` is optional here; without it you are limited to unauthenticated GitHub API rate limits.

## Chapter 3 — live triage

Polls for open issues created since the last run (tracked in `.last_run`), classifies each issue, and posts a formatted comment on the issue.

Before running the poller against your fork, seed the fixture issues once:

```bash
cd chapter-03
uv run python scripts/seed_issues.py
```

```bash
cd chapter-03
uv run python poll.py
```

Run on a schedule (cron, systemd timer, GitHub Action, etc.) to keep triage up to date. `GITHUB_TOKEN` is required.

You can still run the chapter 2 evaluation script from this directory:

```bash
uv run python classify.py
```

## Chapter 4 — tools, DI, and tests

Builds on chapter 3 by giving the agent explicit tools for related-issue lookup, repository context, and CI status. The chapter also introduces a thin `GitHubClient`, dependency injection via `Deps`, and the first test suite.

Run the batch classifier:

```bash
cd chapter-04
uv run python classify.py
```

Run the live poller:

```bash
cd chapter-04
uv run python poll.py
```

Run the tests:

```bash
cd chapter-04
uv run pytest
```

## Agent overview

Chapters 2-3 share the same core pattern:

- **`models.py`** — structured output (`IssueClassification`) with Pydantic
- **`agent.py`** — Pydantic AI agent (`anthropic:claude-sonnet-4-6`) with a system prompt for issue categories
- **`classify.py`** — fetch issues, run the agent with retries on transient API errors, report results

Chapter 3 adds **`comment.py`** (format and post GitHub comments) and **`poll.py`** (incremental polling loop).

Chapter 4 keeps that flow and adds:

- **`github_client.py`** — reusable GitHub API wrapper for agent tools
- **`deps.py`** — injected runtime dependencies for the agent
- **`tests/test_agent_tools.py`** — tests for tool usage and tool-call budgets

Labels: `bug`, `feature-request`, `question`, `duplicate`, `spam`.
