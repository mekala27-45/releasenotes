from __future__ import annotations

from collections import Counter

from .classify import prepare
from .models import GROUPS, Release
from .versioning import suggest_version

AUDIENCE_GROUPS = {
    "user": ["breaking", "security", "features", "fixes", "performance",
             "deprecations"],
    "developer": GROUPS,
    "operator": ["breaking", "security", "deprecations", "performance",
                 "build", "fixes"],
}


def _count_phrase(groups, names):
    parts = []
    labels = {"breaking": "breaking change", "security": "security fix",
              "features": "new feature", "fixes": "fix",
              "performance": "performance improvement",
              "deprecations": "deprecation", "documentation": "documentation update",
              "refactoring": "refactoring change", "tests": "test change",
              "build": "build change", "other": "other change"}
    for name in names:
        count = len(groups.get(name, []))
        if count:
            parts.append(f"{count} {labels[name]}{'s' if count != 1 else ''}")
    if not parts:
        return "no changes in this view"
    if len(parts) == 1:
        return parts[0]
    return ", ".join(parts[:-1]) + f", and {parts[-1]}"


def _highlights(groups, names, limit=3):
    picked = []
    for name in names:
        for entry in groups.get(name, []):
            picked.append(entry.headline)
            if len(picked) == limit:
                return picked
    return picked


def build_release(entries, config):
    kept, excluded = prepare(entries, config)
    groups = {name: [e for e in kept if e.group == name] for name in GROUPS}
    groups = {k: v for k, v in groups.items() if v}
    version, bump, reason = suggest_version(config.current_version, kept)

    counts = Counter(e.author for e in kept if e.author)
    contributors = sorted(counts, key=lambda a: (-counts[a], a.lower()))
    known = {name.lower() for name in config.known_contributors}
    new_contributors = [a for a in contributors if a.lower() not in known] \
        if known else []

    migration_notes = []
    for entry in kept:
        if entry.breaking:
            note = entry.migration or entry.breaking_note or (
                f"Review {entry.headline.lower()} before upgrading; "
                "callers of the changed surface need an update.")
            migration_notes.append(f"{entry.headline}: {note}")
        elif entry.group == "deprecations":
            note = entry.migration or (
                "Plan to move off the deprecated surface before it is removed.")
            migration_notes.append(f"{entry.headline}: {note}")

    summaries = {}
    for audience, names in AUDIENCE_GROUPS.items():
        visible = [n for n in names if n in groups]
        highlights = _highlights(groups, visible)
        lead = {
            "user": f"This release brings {_count_phrase(groups, visible)}.",
            "developer": (f"{len(kept)} changes land in this release: "
                          f"{_count_phrase(groups, visible)}."),
            "operator": (f"Operationally this release carries "
                         f"{_count_phrase(groups, visible)}."),
        }[audience]
        if highlights:
            lead += " Highlights: " + "; ".join(highlights) + "."
        if audience == "operator" and groups.get("security"):
            lead += " Apply the security fixes promptly."
        if audience != "user" and migration_notes:
            lead += (f" {len(migration_notes)} migration note"
                     f"{'s' if len(migration_notes) != 1 else ''} below.")
        summaries[audience] = lead

    stats = {
        "changes": len(kept),
        "excluded": len(excluded),
        "contributors": len(contributors),
        "breaking": len(groups.get("breaking", [])),
        "security": len(groups.get("security", [])),
        "features": len(groups.get("features", [])),
        "fixes": len(groups.get("fixes", [])),
        "pull_requests": len({e.pr for e in kept if e.pr is not None}),
        "groups": {k: len(v) for k, v in groups.items()},
    }
    return Release(config=config, entries=kept, excluded=excluded,
                   groups=groups, contributors=contributors,
                   new_contributors=new_contributors, version=version,
                   bump=bump, bump_reason=reason, summaries=summaries,
                   migration_notes=migration_notes, stats=stats)
