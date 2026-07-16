#!/usr/bin/env python3
"""Seed a fork of triage-lab with fixture issues from issues/issues.json.

GitHub forks do not copy issues. Run this once against your fork before
classify.py or poll.py can use it.

Usage:
    cd triage-lab
    export GITHUB_REPO=you/triage-lab
    export GITHUB_TOKEN=ghp_...
    python scripts/seed_issues.py
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
ISSUES_FILE = ROOT / "issues" / "issues.json"
LABEL_COLORS = {
    "bug": "d73a4a",
    "feature-request": "a2eeef",
    "question": "d876e3",
    "duplicate": "cfd3d7",
    "spam": "f9d0c4",
}


def api(token: str) -> tuple[str, dict[str, str]]:
    repo = os.environ["GITHUB_REPO"]
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    return repo, headers


def ensure_labels(client: httpx.Client, repo: str, headers: dict[str, str], labels: list[str]) -> None:
    response = client.get(
        f"https://api.github.com/repos/{repo}/labels",
        headers=headers,
        params={"per_page": 100},
    )
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, list):
        sys.exit(f"Unexpected labels response from GitHub: {payload}")
    existing = {label["name"] for label in payload}
    for name in labels:
        if name in existing:
            continue
        create = client.post(
            f"https://api.github.com/repos/{repo}/labels",
            headers=headers,
            json={"name": name, "color": LABEL_COLORS.get(name, "ededed")},
        )
        create.raise_for_status()
        print(f"  created label {name}")


def create_issue(
    client: httpx.Client,
    repo: str,
    headers: dict[str, str],
    fixture: dict,
) -> int:
    body = fixture["body"]
    if fixture.get("notes"):
        body += f"\n\n---\n_Fixture `{fixture['id']}` — {fixture['notes']}_"

    response = client.post(
        f"https://api.github.com/repos/{repo}/issues",
        headers=headers,
        json={"title": fixture["title"], "body": body, "labels": fixture["labels"]},
    )
    response.raise_for_status()
    number = response.json()["number"]

    if fixture.get("state") == "closed":
        client.patch(
            f"https://api.github.com/repos/{repo}/issues/{number}",
            headers=headers,
            json={"state": "closed"},
        ).raise_for_status()

    return number


def main() -> None:
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        sys.exit("GITHUB_TOKEN is required")

    repo, headers = api(token)
    data = json.loads(ISSUES_FILE.read_text())
    fixtures = data["issues"]

    print(f"Seeding {len(fixtures)} issues into {repo} ...")
    with httpx.Client(timeout=30.0) as client:
        ensure_labels(client, repo, headers, data["repo_labels"])
        mapping: dict[str, int] = {}
        for fixture in fixtures:
            number = create_issue(client, repo, headers, fixture)
            mapping[fixture["id"]] = number
            print(f"  #{number:4d}  {fixture['labels'][0]:16s}  {fixture['id']}")
            time.sleep(0.5)

    out = ROOT / "issues" / "github_numbers.json"
    out.write_text(json.dumps(mapping, indent=2) + "\n")
    print(f"\nWrote {out} — map fixture ids to GitHub issue numbers on this fork.")


if __name__ == "__main__":
    main()
