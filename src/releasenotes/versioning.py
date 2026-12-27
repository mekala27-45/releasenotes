from __future__ import annotations

import re

from .models import Refusal

SEMVER = re.compile(
    r"^v?(?P<major>0|[1-9]\d*)\.(?P<minor>0|[1-9]\d*)\.(?P<patch>0|[1-9]\d*)"
    r"(?:-(?P<pre>[0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?$")


def parse_version(text):
    match = SEMVER.match(text.strip())
    if not match:
        raise Refusal([f"current version is not semantic versioning: {text}"])
    return (int(match.group("major")), int(match.group("minor")),
            int(match.group("patch")), match.group("pre") or "")


def suggest_version(current, entries):
    major, minor, patch, pre = parse_version(current)
    breaking = [e for e in entries if e.breaking]
    features = [e for e in entries if e.group == "features"]
    if breaking:
        if major == 0:
            bump, version = "minor", f"0.{minor + 1}.0"
            reason = (f"{len(breaking)} breaking change"
                      f"{'s' if len(breaking) != 1 else ''} before 1.0.0 "
                      "moves the minor version")
        else:
            bump, version = "major", f"{major + 1}.0.0"
            reason = (f"{len(breaking)} breaking change"
                      f"{'s' if len(breaking) != 1 else ''} requires a major bump")
    elif features:
        bump, version = "minor", f"{major}.{minor + 1}.0"
        reason = (f"{len(features)} new feature"
                  f"{'s' if len(features) != 1 else ''} and no breaking "
                  "changes moves the minor version")
    else:
        bump, version = "patch", f"{major}.{minor}.{patch + 1}"
        reason = "fixes and internal changes only, so the patch version moves"
    if pre:
        reason += f"; prerelease tag {pre} is dropped for the release"
    return version, bump, reason
