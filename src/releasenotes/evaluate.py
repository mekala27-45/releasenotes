from __future__ import annotations

from .ingest import parse_input
from .models import Config, Entry, Refusal
from .sample import SAMPLE_CONFIG, sample_entries
from .summarize import build_release
from .versioning import suggest_version


def _check(name, condition, detail=""):
    return {"name": name, "passed": bool(condition), "detail": detail}


def run_evaluation():
    checks = []
    release = build_release(sample_entries(), SAMPLE_CONFIG)
    expected_groups = {"breaking": 1, "security": 1, "features": 2,
                       "fixes": 1, "performance": 1, "deprecations": 1,
                       "documentation": 1, "refactoring": 1, "tests": 1,
                       "build": 1}
    checks.append(_check("sample groups exact",
                         release.stats["groups"] == expected_groups,
                         str(release.stats["groups"])))
    checks.append(_check("duplicate pull request excluded once",
                         len(release.excluded) == 1
                         and release.excluded[0].excluded == "duplicate"))
    checks.append(_check("breaking change forces major bump",
                         release.version == "2.0.0" and release.bump == "major"))
    checks.append(_check("new contributor detected",
                         release.new_contributors == ["Sam Ortiz"]))
    checks.append(_check("migration notes cover breaking and deprecation",
                         len(release.migration_notes) == 2
                         and "signing secret" in release.migration_notes[0]))
    checks.append(_check("audience summaries differ",
                         len(set(release.summaries.values())) == 3
                         and "security" in release.summaries["operator"].lower()))

    cases = [
        ("0.9.3", [Entry(title="feat!: drop the old format")], "0.10.0"),
        ("1.2.3", [Entry(title="feat: add export")], "1.3.0"),
        ("1.2.3", [Entry(title="fix: repair totals")], "1.2.4"),
        ("2.0.0-rc.1", [Entry(title="fix: repair totals")], "2.0.1"),
    ]
    for current, entries, expected in cases:
        built = build_release(entries, Config(current_version=current))
        checks.append(_check(f"semver {current} to {expected}",
                             built.version == expected, built.version))

    reverted = build_release([
        Entry(title="feat: risky import path", sha="aaaaaaa1"),
        Entry(title='Revert "feat: risky import path"', sha="bbbbbbb2",
              body="This reverts commit aaaaaaa1."),
        Entry(title="fix: keep the totals honest", sha="ccccccc3"),
    ], Config(current_version="1.0.0"))
    checks.append(_check("revert pair cancels inside one release",
                         reverted.stats["changes"] == 1
                         and len(reverted.excluded) == 2))

    merged = build_release([
        Entry(title="Merge pull request #77 from team/export", sha="ddddddd4",
              body="feat: export audit trail\n\nDetails follow."),
    ], Config(current_version="1.0.0"))
    checks.append(_check("merge commit reads pull request title from body",
                         merged.entries[0].pr == 77
                         and merged.groups["features"][0].headline
                         == "Export audit trail"))

    log = parse_input("abc1234 feat: add export (#9)\ndef5678 fix: repair totals\n")
    checks.append(_check("oneline git log parses sha and pull request",
                         len(log) == 2 and log[0].sha == "abc1234"))
    records = parse_input(
        "abc1234\nAuthor: Sam Ortiz\nfeat!: new token format\n\n"
        "BREAKING CHANGE: old tokens stop working.\n---\n"
        "def5678\nfix: repair totals\n")
    built = build_release(records, Config(current_version="3.1.0"))
    checks.append(_check("record git log parses author body and breaking footer",
                         built.version == "4.0.0"
                         and built.contributors == ["Sam Ortiz"]))

    refusals = [
        ("empty input refused", lambda: parse_input("  \n")),
        ("malformed JSON refused", lambda: parse_input("[{bad")),
        ("invalid version refused",
         lambda: build_release([Entry(title="fix: x")],
                               Config(current_version="1.2"))),
        ("conflicting sha refused", lambda: build_release([
            Entry(title="feat: one", sha="abc1234"),
            Entry(title="fix: other", sha="abc1234")], Config())),
        ("all excluded refused", lambda: build_release(
            [Entry(title="chore: tidy")], Config(exclude_types=["chore"]))),
    ]
    for name, action in refusals:
        try:
            action()
            checks.append(_check(name, False, "no refusal raised"))
        except Refusal:
            checks.append(_check(name, True))

    passed = sum(1 for c in checks if c["passed"])
    return {"passed": passed, "total": len(checks), "checks": checks,
            "ok": passed == len(checks)}
