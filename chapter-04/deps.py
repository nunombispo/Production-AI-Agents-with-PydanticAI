from dataclasses import dataclass

from github_client import GitHubClient


@dataclass
class Deps:
    github: GitHubClient
    repo: str
