# releasenotes

Release notes generator in Python. It reads git log text, commit JSON,
CSV exports, and pull request titles, then groups the changes, suggests
the next semantic version, and writes notes for three audiences: users,
developers, and operators.

Live demo: https://mekala27-45.github.io/releasenotes/

## Why

Release notes written by hand at ship time miss the breaking change,
bury the security fix, and pick the version number by mood. This tool
reads the change history that already exists and turns it into grouped,
audience aware notes with a version suggestion that follows the rules:
breaking changes move the major version, features move the minor,
everything else moves the patch.

## What it does

- Ingests JSON entry lists, CSV exports, `git log --oneline` output,
  plain subject lines, and record style git log blocks with author and
  body. Squash merge titles carry the pull request number; merge
  commits read the real title from the body.
- Parses conventional commits: type, scope, breaking bang, and
  `BREAKING CHANGE:` footers. `Migration:` body lines become migration
  notes verbatim.
- Groups changes into breaking, security, features, fixes, performance,
  deprecations, documentation, refactoring, tests, build, and other.
  Security wins over the commit type when labels or wording name a
  vulnerability, a CVE identifier, XSS, CSRF, or an auth bypass.
- Deduplicates by pull request number, sha, or normalized title, and
  cancels a change reverted inside the same release. Excluded entries
  stay visible with the reason.
- Suggests the next version with the reason stated, including the
  pre-1.0 rule where breaking changes move the minor version, and
  prerelease tags dropping on release.
- Writes a summary per audience. Users see user facing groups,
  developers see everything plus migration counts, operators see
  breaking, security, deprecation, performance, build, and fixes with
  an apply promptly note when security fixes land.
- Credits contributors by change count and flags first release
  contributors against a known list in config.
- Exports Markdown notes, a Keep a Changelog style section, escaped
  HTML with no scripts, and JSON.
- Refuses instead of guessing: empty input, malformed JSON or CSV,
  entries without titles, one sha with two titles, a current version
  that is not semantic versioning, unknown config fields, and input
  where exclusions remove every change. Every problem is listed.

## Quick start

No dependencies. Python 3.11 or newer.

```bash
PYTHONPATH=src python -m releasenotes demo
PYTHONPATH=src python -m releasenotes eval
PYTHONPATH=src python -m releasenotes generate examples/commits.json --config examples/config.json
PYTHONPATH=src python -m releasenotes generate examples/gitlog.txt --config examples/config.json --out release-out
git log v1.4.2..HEAD --oneline | PYTHONPATH=src python -m releasenotes generate - --project ledgerline --version 1.4.2
```

Exit codes: 0 success, 1 evaluation failure, 2 refused input.

## Input shapes

JSON list of objects with `title` or `subject`, plus optional `sha`,
`body`, `author`, `pr`, and `labels`. CSV with a title, subject, or
message column. Git log oneline lines. Record blocks separated by a
line of three dashes: sha line, optional `Author:` line, subject,
blank line, body. Config JSON carries project, current version, repo
URL for pull request and commit links, date, known contributors, and
excluded commit types.

## Verification

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
PYTHONPATH=src python -m releasenotes eval
```

27 unit tests. Evaluation runs 19 labeled gates: exact group counts on
the sample release, duplicate exclusion, major bump, new contributor
detection, migration notes, distinct audience summaries, four semver
cases, revert cancellation, merge commit title recovery, both git log
shapes, and five refusals.

## Architecture

See [docs/architecture.md](docs/architecture.md). Ingest, classify,
versioning, summarize, and render stay separate so each rule is
testable on its own. Everything is deterministic and offline.

## Limits

- Grouping follows titles, labels, and footers. A change with a vague
  title lands in other changes rather than being guessed into a group.
- Security detection is wording and label based. It catches named
  vulnerability classes, not every security relevant diff.
- Summaries are assembled from counts and highlights. They read
  plainly and never invent a benefit the titles do not state.
- One release at a time. Multi release history assembly is roadmap
  work, along with tag range reading straight from a local repository.

## License

MIT. See [LICENSE](LICENSE).
