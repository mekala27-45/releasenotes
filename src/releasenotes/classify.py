from __future__ import annotations

import re

from .ingest import extract_pr
from .models import Refusal

CONVENTIONAL = re.compile(
    r"^(?P<type>[a-z]+)(?:\((?P<scope>[^)]+)\))?(?P<bang>!)?:\s+(?P<desc>.+)$")
BREAKING_FOOTER = re.compile(r"(?im)^BREAKING[ -]CHANGE:\s*(.+)$")
MIGRATION = re.compile(r"(?im)^Migration:\s*(.+)$")
REVERT = re.compile(r'^Revert\s+"(.+)"\s*$', re.I)
REVERT_SHA = re.compile(r"(?i)this reverts commit ([0-9a-f]{7,40})")

TYPE_GROUPS = {
    "feat": "features", "feature": "features",
    "fix": "fixes", "bugfix": "fixes", "hotfix": "fixes",
    "perf": "performance",
    "security": "security", "sec": "security",
    "deprecate": "deprecations", "deprecation": "deprecations",
    "docs": "documentation", "doc": "documentation",
    "refactor": "refactoring",
    "test": "tests", "tests": "tests",
    "build": "build", "ci": "build", "chore": "build",
    "style": "refactoring", "revert": "other",
}

SECURITY_WORDS = re.compile(
    r"\b(cve-\d{4}-\d+|xss|csrf|sql injection|auth bypass|"
    r"privilege escalation|remote code execution|vulnerabilit\w*|"
    r"security (fix|patch|issue|hole)|sanitize\w* (input|html)|"
    r"escape\w* user input)\b", re.I)
DEPRECATION_WORDS = re.compile(r"\bdeprecat\w*\b", re.I)
PERF_WORDS = re.compile(
    r"\b(speed up|faster|cache|latency|throughput|optimi[sz]e)\b", re.I)


def classify(entry):
    extract_pr(entry)
    revert = REVERT.match(entry.title)
    if revert:
        entry.reverts = revert.group(1)
        entry.description = entry.title
        sha_match = REVERT_SHA.search(entry.body)
        if sha_match:
            entry.reverts = sha_match.group(1)
        entry.group = "other"
        return entry
    match = CONVENTIONAL.match(entry.title)
    if match:
        entry.type = match.group("type")
        entry.scope = (match.group("scope") or "").strip()
        entry.description = match.group("desc").strip()
        entry.breaking = bool(match.group("bang"))
    else:
        entry.description = entry.title
    footer = BREAKING_FOOTER.search(entry.body)
    if footer:
        entry.breaking = True
        entry.breaking_note = footer.group(1).strip()
    migration = MIGRATION.search(entry.body)
    if migration:
        entry.migration = migration.group(1).strip()
    labels = {label.lower() for label in entry.labels}
    haystack = f"{entry.title}\n{entry.body}"
    if entry.breaking:
        entry.group = "breaking"
    elif (entry.type in ("security", "sec") or entry.scope.lower() == "security"
          or "security" in labels or SECURITY_WORDS.search(haystack)):
        entry.group = "security"
    elif entry.type in TYPE_GROUPS:
        entry.group = TYPE_GROUPS[entry.type]
    elif "enhancement" in labels or "feature" in labels:
        entry.group = "features"
    elif "bug" in labels:
        entry.group = "fixes"
    elif DEPRECATION_WORDS.search(entry.title):
        entry.group = "deprecations"
    elif PERF_WORDS.search(entry.title):
        entry.group = "performance"
    else:
        entry.group = "other"
    if entry.group != "breaking" and DEPRECATION_WORDS.search(entry.title) \
            and entry.type in ("feat", "feature"):
        entry.group = "deprecations"
    return entry


def _norm(text):
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def prepare(entries, config):
    """Classify, dedupe, cancel revert pairs, apply exclusions."""
    for entry in entries:
        classify(entry)
    problems = []
    by_sha = {}
    for entry in entries:
        if entry.sha:
            prior = by_sha.get(entry.sha.lower())
            if prior and _norm(prior.title) != _norm(entry.title):
                problems.append(
                    f"sha {entry.sha} appears with two different titles")
            by_sha[entry.sha.lower()] = entry
    if problems:
        raise Refusal(problems)

    excluded, kept, seen = [], [], {}
    for entry in entries:
        key = None
        if entry.pr is not None:
            key = ("pr", entry.pr)
        elif entry.sha:
            key = ("sha", entry.sha.lower())
        else:
            key = ("title", _norm(entry.title))
        if key in seen:
            entry.excluded = "duplicate"
            excluded.append(entry)
        else:
            seen[key] = entry
            kept.append(entry)

    by_title = {_norm(e.title): e for e in kept}
    by_sha_kept = {e.sha.lower(): e for e in kept if e.sha}
    remaining = []
    for entry in kept:
        if entry.reverts:
            target = (by_sha_kept.get(entry.reverts.lower())
                      or by_title.get(_norm(entry.reverts)))
            if target is not None and target is not entry:
                target.excluded = "reverted in this release"
                entry.excluded = "reverts a change in this release"
                excluded.extend([target, entry])
                continue
            entry.description = entry.title
            entry.group = "fixes"
        remaining.append(entry)
    kept = [e for e in remaining if not e.excluded]

    final = []
    for entry in kept:
        if entry.type and entry.type in config.exclude_types:
            entry.excluded = f"type {entry.type} excluded by config"
            excluded.append(entry)
        else:
            final.append(entry)
    if not final:
        raise Refusal(["no changes remain after deduplication and exclusions"])
    return final, excluded
