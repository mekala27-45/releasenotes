from __future__ import annotations

from .models import Config, Entry

SAMPLE_CONFIG = Config(
    project="ledgerline", current_version="1.4.2", date="2026-12-22",
    repo_url="https://github.com/example/ledgerline",
    known_contributors=["Ajay Mekala", "Priya Nair"])


def sample_entries():
    return [
        Entry(title="feat(api)!: require signed webhooks (#212)", sha="a1b2c3d4",
              author="Ajay Mekala",
              body="BREAKING CHANGE: unsigned webhook deliveries are rejected.\n"
                   "Migration: set the signing secret and resend a test event."),
        Entry(title="fix(auth): close session fixation hole, CVE-2026-12345 (#211)",
              sha="b2c3d4e5", author="Priya Nair"),
        Entry(title="feat(export): add scheduled CSV exports (#210)",
              sha="c3d4e5f6", author="Sam Ortiz"),
        Entry(title="feat(search): saved filters for the reports page (#209)",
              sha="d4e5f6a7", author="Ajay Mekala"),
        Entry(title="fix(billing): stop double charging on retry (#208)",
              sha="e5f6a7b8", author="Priya Nair"),
        Entry(title="perf(queries): cache dashboard aggregates (#207)",
              sha="f6a7b8c9", author="Sam Ortiz"),
        Entry(title="feat(api): deprecate the v1 tokens endpoint (#206)",
              sha="a7b8c9d0", author="Ajay Mekala",
              body="Migration: move callers to the v2 tokens endpoint."),
        Entry(title="docs: document webhook signing (#205)", sha="b8c9d0e1",
              author="Sam Ortiz"),
        Entry(title="refactor(core): split the ledger writer (#204)",
              sha="c9d0e1f2", author="Priya Nair"),
        Entry(title="test(api): cover webhook signature failures (#203)",
              sha="d0e1f2a3", author="Ajay Mekala"),
        Entry(title="ci: pin the release workflow actions (#202)",
              sha="e1f2a3b4", author="Priya Nair"),
        Entry(title="feat(export): add scheduled CSV exports (#210)",
              sha="c3d4e5f6", author="Sam Ortiz"),
    ]
