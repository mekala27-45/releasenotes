import json
import unittest

from releasenotes.classify import classify
from releasenotes.evaluate import run_evaluation
from releasenotes.ingest import parse_input
from releasenotes.models import Config, Entry, Refusal
from releasenotes.render import (render_changelog, render_html, render_json,
                                 render_markdown)
from releasenotes.sample import SAMPLE_CONFIG, sample_entries
from releasenotes.summarize import build_release
from releasenotes.versioning import suggest_version


class ClassifyTests(unittest.TestCase):
    def test_conventional_scope_and_bang(self):
        entry = classify(Entry(title="feat(api)!: require signed webhooks"))
        self.assertEqual((entry.type, entry.scope, entry.breaking, entry.group),
                         ("feat", "api", True, "breaking"))

    def test_security_keyword_beats_fix_type(self):
        entry = classify(Entry(title="fix: patch XSS in profile names"))
        self.assertEqual(entry.group, "security")

    def test_security_label(self):
        entry = classify(Entry(title="Update session handling",
                               labels=["security"]))
        self.assertEqual(entry.group, "security")

    def test_bug_label_and_enhancement_label(self):
        self.assertEqual(classify(Entry(title="Repair totals",
                                        labels=["bug"])).group, "fixes")
        self.assertEqual(classify(Entry(title="Saved filters",
                                        labels=["enhancement"])).group,
                         "features")

    def test_deprecation_feature_moves_group(self):
        entry = classify(Entry(title="feat: deprecate the v1 endpoint"))
        self.assertEqual(entry.group, "deprecations")

    def test_plain_title_lands_in_other(self):
        self.assertEqual(classify(Entry(title="Tidy the readme art")).group,
                         "other")

    def test_breaking_footer_and_migration_line(self):
        entry = classify(Entry(
            title="feat: new token format",
            body="BREAKING CHANGE: old tokens stop working.\n"
                 "Migration: rotate tokens before upgrading."))
        self.assertTrue(entry.breaking)
        self.assertEqual(entry.migration, "rotate tokens before upgrading.")


class IngestTests(unittest.TestCase):
    def test_json_entries(self):
        entries = parse_input(json.dumps(
            [{"title": "feat: add export", "author": "Sam", "pr": 9}]))
        self.assertEqual(entries[0].pr, 9)

    def test_csv_entries(self):
        entries = parse_input("sha,title,author\nabc1234,fix: totals,Sam\n")
        self.assertEqual(entries[0].author, "Sam")

    def test_json_without_title_refuses(self):
        with self.assertRaises(Refusal):
            parse_input('[{"sha": "abc1234"}]')

    def test_csv_without_title_column_refuses(self):
        with self.assertRaises(Refusal):
            parse_input("sha,author\nabc1234,Sam\n", "csv")


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.release = build_release(sample_entries(), SAMPLE_CONFIG)

    def test_sample_stats(self):
        self.assertEqual(self.release.stats["changes"], 11)
        self.assertEqual(self.release.stats["pull_requests"], 11)
        self.assertEqual(self.release.version, "2.0.0")

    def test_contributors_sorted_by_count_then_name(self):
        self.assertEqual(self.release.contributors,
                         ["Ajay Mekala", "Priya Nair", "Sam Ortiz"])

    def test_markdown_has_links_and_sections(self):
        text = render_markdown(self.release)
        self.assertIn("## Breaking changes", text)
        self.assertIn("[#212](https://github.com/example/ledgerline/pull/212)",
                      text)
        self.assertIn("## Migration notes", text)
        self.assertIn("First release from Sam Ortiz", text)

    def test_changelog_headings(self):
        text = render_changelog(self.release)
        self.assertIn("## [2.0.0] - 2026-12-22", text)
        self.assertIn("### Security", text)
        self.assertIn("### Deprecated", text)

    def test_json_round_trip(self):
        data = json.loads(render_json(self.release))
        self.assertEqual(data["bump"], "major")
        self.assertEqual(len(data["groups"]["features"]), 2)

    def test_html_escapes_titles(self):
        release = build_release(
            [Entry(title="fix: escape <script> in names")], Config())
        self.assertNotIn("<script>", render_html(release))

    def test_excluded_types(self):
        release = build_release(
            [Entry(title="chore: tidy"), Entry(title="fix: totals")],
            Config(exclude_types=["chore"]))
        self.assertEqual(release.stats["changes"], 1)
        self.assertEqual(len(release.excluded), 1)

    def test_revert_of_unknown_change_is_a_fix(self):
        release = build_release(
            [Entry(title='Revert "feat: older change"')], Config())
        self.assertEqual(release.entries[0].group, "fixes")

    def test_sha_conflicts_checked_before_title_cleanup(self):
        for other in ("feat!: rename endpoint (#8)", "feat: rename endpoint (#9)"):
            with self.subTest(other=other), self.assertRaisesRegex(
                    Refusal, "two different titles"):
                build_release([Entry("feat: rename endpoint (#8)", sha="abc1234"),
                               Entry(other, sha="ABC1234")], Config())

    def test_title_dedup_keeps_breaking_markers_and_unicode(self):
        entries = parse_input("feat: rename\nfeat!: rename\nfix: 保存\n"
                              "fix: 取消\nfix:   保存\n")
        release = build_release(entries, Config(current_version="1.2.3"))
        self.assertEqual(release.version, "2.0.0")
        self.assertEqual(release.stats["groups"],
                         {"features": 1, "breaking": 1, "fixes": 2})
        self.assertEqual(len(release.excluded), 1)

    def test_revert_of_squash_commit_uses_quoted_pr(self):
        entries = parse_input('abc2345 Revert "feat: ship (#42)"\n'
                              'abc1234 feat: ship (#42)\nabc3456 fix: minor\n')
        release = build_release(entries, Config(current_version="1.2.3"))
        self.assertEqual(release.version, "1.2.4")
        self.assertEqual([e.sha for e in release.entries], ["abc3456"])
        self.assertEqual(len(release.excluded), 2)

    def test_revert_does_not_cancel_another_pr_with_same_title(self):
        entries = parse_input('feat: ship (#43)\nRevert "feat: ship (#42)"')
        release = build_release(entries, Config())
        self.assertEqual(release.stats["groups"], {"features": 1, "fixes": 1})

    def test_explicit_pr_keeps_merge_title_and_squash_cleanup(self):
        entries = parse_input(json.dumps([
            {"title": "Merge pull request #34 from alice/fix", "pr": 34,
             "body": "feat!: update api\n\nMigration: Rotate keys."},
            {"title": "fix: minor (#45)", "pr": 45}]))
        release = build_release(entries, Config(current_version="1.2.3"))
        self.assertEqual(release.version, "2.0.0")
        self.assertEqual(release.migration_notes, ["Update api: Rotate keys."])
        self.assertEqual([(e.pr, e.title) for e in release.entries],
                         [(34, "feat!: update api"), (45, "fix: minor")])


class VersionTests(unittest.TestCase):
    def test_patch_for_fixes_only(self):
        version, bump, _ = suggest_version(
            "1.2.3", [classify(Entry(title="fix: totals"))])
        self.assertEqual((version, bump), ("1.2.4", "patch"))

    def test_invalid_version_refuses(self):
        with self.assertRaises(Refusal):
            suggest_version("release-9", [])


class EvaluationTests(unittest.TestCase):
    def test_all_gates_pass(self):
        result = run_evaluation()
        failures = [c for c in result["checks"] if not c["passed"]]
        self.assertEqual(failures, [])
        self.assertGreaterEqual(result["total"], 15)


if __name__ == "__main__":
    unittest.main()
