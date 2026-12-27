from __future__ import annotations

import csv
import io
import json
import re

from .models import Entry, Refusal

SHA_RE = re.compile(r"^[0-9a-f]{7,40}$", re.I)
PR_RE = re.compile(r"\(#(\d+)\)\s*$")
MERGE_RE = re.compile(r"^Merge pull request #(\d+)(?: from \S+)?\s*$", re.I)


def _entry_from_dict(row, index, problems):
    if not isinstance(row, dict):
        problems.append(f"entry {index} must be an object")
        return None
    title = row.get("title") or row.get("subject") or row.get("message") or ""
    if not isinstance(title, str) or not title.strip():
        problems.append(f"entry {index} has no title")
        return None
    labels = row.get("labels") or []
    if isinstance(labels, str):
        labels = [x.strip() for x in labels.split(";") if x.strip()]
    if not isinstance(labels, list):
        problems.append(f"entry {index} labels must be a list")
        return None
    pr = row.get("pr") or row.get("number")
    if pr is not None:
        try:
            pr = int(pr)
        except (TypeError, ValueError):
            problems.append(f"entry {index} pr must be a number")
            return None
    return Entry(
        title=title.strip().splitlines()[0].strip(),
        sha=str(row.get("sha") or row.get("commit") or "").strip(),
        body=str(row.get("body") or ""),
        author=str(row.get("author") or row.get("contributor") or "").strip(),
        pr=pr,
        labels=[str(x) for x in labels],
    )


def parse_json(text):
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise Refusal([f"invalid JSON: {exc.msg} at line {exc.lineno}"])
    if isinstance(data, dict):
        data = data.get("commits") or data.get("entries") or data.get("pull_requests")
    if not isinstance(data, list) or not data:
        raise Refusal(["JSON input must be a non-empty list of entries"])
    problems, entries = [], []
    for i, row in enumerate(data, 1):
        entry = _entry_from_dict(row, i, problems)
        if entry:
            entries.append(entry)
    if problems:
        raise Refusal(problems)
    return entries


def parse_csv(text):
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames or not ({"title", "subject", "message"} & set(reader.fieldnames)):
        raise Refusal(["CSV input needs a title, subject, or message column"])
    rows = list(reader)
    if not rows:
        raise Refusal(["CSV input has no rows"])
    problems, entries = [], []
    for i, row in enumerate(rows, 1):
        entry = _entry_from_dict({k: v for k, v in row.items() if k}, i, problems)
        if entry:
            entries.append(entry)
    if problems:
        raise Refusal(problems)
    return entries


def parse_git_log(text):
    """Accept three shapes.

    1. Records separated by a line of three dashes, each record:
       sha, author, subject, blank line, body. Author line optional
       when prefixed with Author:.
    2. git log --oneline lines: short sha then subject.
    3. Plain subject lines, one change per line.
    """
    text = text.strip()
    if not text:
        raise Refusal(["input is empty"])
    entries = []
    if re.search(r"(?m)^---\s*$", text):
        for block in re.split(r"(?m)^---\s*$", text):
            lines = [ln.rstrip() for ln in block.strip().splitlines()]
            if not lines:
                continue
            sha, author = "", ""
            if SHA_RE.match(lines[0].strip()):
                sha = lines.pop(0).strip()
            if lines and lines[0].lower().startswith("author:"):
                author = lines.pop(0).split(":", 1)[1].strip()
            if not lines:
                raise Refusal(["git log record has no subject line"])
            entries.append(Entry(title=lines[0].strip(), sha=sha, author=author,
                                 body="\n".join(lines[1:]).strip()))
    else:
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split(None, 1)
            if len(parts) == 2 and SHA_RE.match(parts[0]):
                entries.append(Entry(title=parts[1].strip(), sha=parts[0]))
            else:
                entries.append(Entry(title=line))
    if not entries:
        raise Refusal(["no entries found in input"])
    return entries


def parse_input(text, fmt="auto"):
    if fmt == "json" or (fmt == "auto" and text.lstrip()[:1] in "[{"):
        return parse_json(text)
    if fmt == "csv":
        return parse_csv(text)
    if fmt == "auto":
        first = text.lstrip().splitlines()[0] if text.strip() else ""
        if "," in first and any(k in first for k in ("title", "subject", "sha")):
            return parse_csv(text)
    return parse_git_log(text)


def extract_pr(entry):
    match = PR_RE.search(entry.title)
    if match:
        if entry.pr is None:
            entry.pr = int(match.group(1))
        entry.title = PR_RE.sub("", entry.title).strip()
        return entry
    match = MERGE_RE.match(entry.title)
    if match:
        if entry.pr is None:
            entry.pr = int(match.group(1))
        body_lines = [ln.strip() for ln in entry.body.splitlines() if ln.strip()]
        if body_lines:
            entry.title = body_lines[0]
            entry.body = "\n".join(body_lines[1:])
    return entry
