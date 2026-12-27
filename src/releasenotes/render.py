from __future__ import annotations

import html
import json

from .models import GROUPS, GROUP_TITLES


def _link(entry, config):
    base = config.repo_url.rstrip("/")
    if base and entry.pr is not None:
        return f"[#{entry.pr}]({base}/pull/{entry.pr})"
    if base and entry.sha:
        return f"[{entry.sha[:7]}]({base}/commit/{entry.sha})"
    if entry.pr is not None:
        return f"#{entry.pr}"
    if entry.sha:
        return entry.sha[:7]
    return ""


def _line(entry, config):
    scope = f"**{entry.scope}:** " if entry.scope else ""
    ref = _link(entry, config)
    author = f" by {entry.author}" if entry.author else ""
    suffix = f" ({ref}{author})" if ref else (f" ({author.strip()})" if author else "")
    return f"- {scope}{entry.headline}{suffix}"


def render_markdown(release):
    cfg = release.config
    date = f" - {cfg.date}" if cfg.date else ""
    lines = [f"# {cfg.project} {release.version}{date}", "",
             f"Suggested version: {cfg.current_version} to {release.version} "
             f"({release.bump} bump). {release.bump_reason}.", ""]
    for audience in ("user", "developer", "operator"):
        lines += [f"## For {audience}s", "", release.summaries[audience], ""]
    for name in GROUPS:
        if name in release.groups:
            lines += [f"## {GROUP_TITLES[name]}", ""]
            lines += [_line(e, cfg) for e in release.groups[name]]
            lines.append("")
    if release.migration_notes:
        lines += ["## Migration notes", ""]
        lines += [f"- {note}" for note in release.migration_notes]
        lines.append("")
    if release.contributors:
        lines += ["## Contributors", "",
                  ", ".join(release.contributors) + "."]
        if release.new_contributors:
            lines += ["", "First release from "
                      + ", ".join(release.new_contributors) + ". Welcome."]
        lines.append("")
    if release.excluded:
        lines += ["## Excluded from these notes", ""]
        lines += [f"- {e.title} ({e.excluded})" for e in release.excluded]
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def render_changelog(release):
    cfg = release.config
    date = f" - {cfg.date}" if cfg.date else ""
    mapping = [("breaking", "Changed"), ("features", "Added"),
               ("fixes", "Fixed"), ("security", "Security"),
               ("deprecations", "Deprecated"), ("performance", "Changed")]
    lines = [f"## [{release.version}]{date}", ""]
    used = set()
    for group, heading in mapping:
        entries = [e for e in release.groups.get(group, []) if id(e) not in used]
        if not entries:
            continue
        used.update(id(e) for e in entries)
        lines += [f"### {heading}", ""]
        lines += [_line(e, cfg) for e in entries]
        lines.append("")
    rest = [e for e in release.entries if id(e) not in used]
    if rest:
        lines += ["### Changed", ""] + [_line(e, cfg) for e in rest] + [""]
    return "\n".join(lines).rstrip() + "\n"


def render_json(release):
    cfg = release.config
    data = {
        "project": cfg.project,
        "current_version": cfg.current_version,
        "version": release.version,
        "bump": release.bump,
        "bump_reason": release.bump_reason,
        "date": cfg.date,
        "summaries": release.summaries,
        "groups": {name: [{"title": e.headline, "scope": e.scope,
                           "author": e.author, "pr": e.pr, "sha": e.sha,
                           "breaking": e.breaking}
                          for e in entries]
                   for name, entries in release.groups.items()},
        "migration_notes": release.migration_notes,
        "contributors": release.contributors,
        "new_contributors": release.new_contributors,
        "excluded": [{"title": e.title, "reason": e.excluded}
                     for e in release.excluded],
        "stats": release.stats,
    }
    return json.dumps(data, indent=2) + "\n"


def render_html(release):
    cfg = release.config
    esc = html.escape
    sections = []
    for name in GROUPS:
        if name not in release.groups:
            continue
        items = "".join(
            f"<li>{esc(e.headline)}"
            + (f" <span>#{e.pr}</span>" if e.pr is not None else "")
            + (f" <span>by {esc(e.author)}</span>" if e.author else "")
            + "</li>"
            for e in release.groups[name])
        sections.append(f"<section><h2>{esc(GROUP_TITLES[name])}</h2>"
                        f"<ul>{items}</ul></section>")
    summaries = "".join(
        f"<section><h2>For {audience}s</h2><p>{esc(text)}</p></section>"
        for audience, text in release.summaries.items())
    migration = ""
    if release.migration_notes:
        items = "".join(f"<li>{esc(n)}</li>" for n in release.migration_notes)
        migration = f"<section><h2>Migration notes</h2><ul>{items}</ul></section>"
    return ("<!DOCTYPE html>\n<html lang=\"en\">\n<head><meta charset=\"utf-8\">"
            f"<title>{esc(cfg.project)} {esc(release.version)} release notes</title>"
            "<style>body{font-family:system-ui,sans-serif;max-width:760px;"
            "margin:2rem auto;padding:0 1rem;line-height:1.55;color:#17202a}"
            "h1{margin-bottom:.25rem}span{color:#5b6b7a;font-size:.9em}</style>"
            f"</head>\n<body><h1>{esc(cfg.project)} {esc(release.version)}</h1>"
            f"<p>{esc(release.bump_reason)}.</p>{summaries}"
            + "".join(sections) + migration + "</body>\n</html>\n")
