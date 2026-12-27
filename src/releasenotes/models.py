from __future__ import annotations

from dataclasses import dataclass, field

GROUPS = [
    "breaking", "security", "features", "fixes", "performance",
    "deprecations", "documentation", "refactoring", "tests",
    "build", "other",
]

GROUP_TITLES = {
    "breaking": "Breaking changes",
    "security": "Security",
    "features": "Features",
    "fixes": "Fixes",
    "performance": "Performance",
    "deprecations": "Deprecations",
    "documentation": "Documentation",
    "refactoring": "Refactoring",
    "tests": "Tests",
    "build": "Build and continuous integration",
    "other": "Other changes",
}


class Refusal(Exception):
    def __init__(self, problems):
        self.problems = list(problems)
        super().__init__("; ".join(self.problems))


@dataclass
class Entry:
    title: str
    sha: str = ""
    body: str = ""
    author: str = ""
    pr: int | None = None
    labels: list = field(default_factory=list)
    type: str = ""
    scope: str = ""
    description: str = ""
    breaking: bool = False
    breaking_note: str = ""
    migration: str = ""
    group: str = "other"
    reverts: str = ""
    excluded: str = ""

    @property
    def headline(self) -> str:
        text = self.description or self.title
        return text[:1].upper() + text[1:] if text else text


@dataclass
class Config:
    project: str = "project"
    current_version: str = "0.1.0"
    repo_url: str = ""
    date: str = ""
    known_contributors: list = field(default_factory=list)
    exclude_types: list = field(default_factory=list)

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict):
            raise Refusal(["config must be a JSON object"])
        allowed = {"project", "current_version", "repo_url", "date",
                   "known_contributors", "exclude_types"}
        problems = [f"unknown config field: {k}" for k in sorted(set(data) - allowed)]
        for key in ("project", "current_version", "repo_url", "date"):
            if key in data and not isinstance(data[key], str):
                problems.append(f"config field {key} must be text")
        for key in ("known_contributors", "exclude_types"):
            if key in data and not (isinstance(data[key], list)
                                    and all(isinstance(x, str) for x in data[key])):
                problems.append(f"config field {key} must be a list of text")
        if problems:
            raise Refusal(problems)
        return cls(**data)


@dataclass
class Release:
    config: Config
    entries: list
    excluded: list
    groups: dict
    contributors: list
    new_contributors: list
    version: str
    bump: str
    bump_reason: str
    summaries: dict
    migration_notes: list
    stats: dict
