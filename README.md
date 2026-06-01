# Production AI Agents with PydanticAI

Companion code for *Production AI Agents with PydanticAI*. Each chapter is a self-contained [uv](https://docs.astral.sh/uv/) project that builds a GitHub issue triage agent with [Pydantic AI](https://ai.pydantic.dev/).

## Prerequisites

- Python 3.10+ (chapters pin 3.12 via `.python-version`)
- [uv](https://docs.astral.sh/uv/getting-started/installation/)
- An [Anthropic API key](https://console.anthropic.com/)
- A GitHub personal access token with `repo` scope (required for chapter 3; optional but recommended for chapter 2 to raise rate limits)

## Repository layout

| Path | Description |
|------|-------------|
| `chapter-02/` | Classify closed issues from a lab repo and compare agent labels to human labels |
| `chapter-03/` | Poll for new open issues and post triage comments via the GitHub API |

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
| `GITHUB_REPO` | No / Yes (Chapter 03) | Target repo as `owner/name` (default: `nunombispo/triage-lab`) |
| `GITHUB_TOKEN` | Chapter 3 only | GitHub PAT for fetching issues and posting comments |

Fork [triage-lab](https://github.com/nunombispo/triage-lab) (in Chapter 03), seed it with labeled issues, and set `GITHUB_REPO` to your fork.

## Chapter 2 — batch evaluation

Fetches up to 50 closed issues, classifies each with Claude, plus an estimated API cost.

```bash
cd chapter-02
uv run python classify.py
```

`GITHUB_TOKEN` is optional here; without it you are limited to unauthenticated GitHub API rate limits.

## Chapter 3 — live triage

Polls for open issues created since the last run (tracked in `.last_run`), classifies each issue, and posts a formatted comment on the issue.

```bash
cd chapter-03
uv run python poll.py
```

Run on a schedule (cron, systemd timer, GitHub Action, etc.) to keep triage up to date. `GITHUB_TOKEN` is required.

You can still run the chapter 2 evaluation script from this directory:

```bash
uv run python classify.py
```

## Agent overview

Both chapters use the same core pattern:

- **`models.py`** — structured output (`IssueClassification`) with Pydantic
- **`agent.py`** — Pydantic AI agent (`anthropic:claude-sonnet-4-6`) with a system prompt for issue categories
- **`classify.py`** — fetch issues, run the agent with retries on transient API errors, report results

Chapter 3 adds **`comment.py`** (format and post GitHub comments) and **`poll.py`** (incremental polling loop).

Labels: `bug`, `feature-request`, `question`, `duplicate`, `spam`.
