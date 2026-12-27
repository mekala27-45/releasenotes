from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .evaluate import run_evaluation
from .ingest import parse_input
from .models import Config, Refusal
from .render import (render_changelog, render_html, render_json,
                     render_markdown)
from .sample import SAMPLE_CONFIG, sample_entries
from .summarize import build_release

RENDERERS = {"markdown": render_markdown, "changelog": render_changelog,
             "html": render_html, "json": render_json}


def _load_config(args):
    data = {}
    if args.config:
        try:
            data = json.loads(Path(args.config).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise Refusal([f"cannot read config: {exc}"])
    config = Config.from_dict(data)
    if args.project:
        config.project = args.project
    if args.version:
        config.current_version = args.version
    if args.repo_url:
        config.repo_url = args.repo_url
    if args.date:
        config.date = args.date
    return config


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="releasenotes",
        description="Turn commits and pull request titles into release notes.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("demo", help="print notes for the built in sample release")
    sub.add_parser("eval", help="run the labeled evaluation gates")
    gen = sub.add_parser("generate", help="generate notes from an input file")
    gen.add_argument("input", help="JSON, CSV, or git log text file, or - for stdin")
    gen.add_argument("--format", choices=["auto", "json", "csv", "log"],
                     default="auto")
    gen.add_argument("--config", help="JSON config file")
    gen.add_argument("--project")
    gen.add_argument("--version", help="current released version, for example 1.4.2")
    gen.add_argument("--repo-url")
    gen.add_argument("--date")
    gen.add_argument("--out", help="directory for notes.md, changelog.md, "
                                   "notes.html, and notes.json")
    gen.add_argument("--output-format", choices=sorted(RENDERERS),
                     default="markdown")
    args = parser.parse_args(argv)
    try:
        if args.command == "eval":
            result = run_evaluation()
            for check in result["checks"]:
                mark = "PASS" if check["passed"] else "FAIL"
                print(f"{mark} {check['name']}")
            print(f"{result['passed']} of {result['total']} gates passed")
            return 0 if result["ok"] else 1
        if args.command == "demo":
            release = build_release(sample_entries(), SAMPLE_CONFIG)
            print(render_markdown(release), end="")
            return 0
        text = sys.stdin.read() if args.input == "-" else \
            Path(args.input).read_text(encoding="utf-8")
        release = build_release(parse_input(text, args.format),
                                _load_config(args))
        if args.out:
            out = Path(args.out)
            out.mkdir(parents=True, exist_ok=True)
            (out / "notes.md").write_text(render_markdown(release), encoding="utf-8")
            (out / "changelog.md").write_text(render_changelog(release), encoding="utf-8")
            (out / "notes.html").write_text(render_html(release), encoding="utf-8")
            (out / "notes.json").write_text(render_json(release), encoding="utf-8")
            print(f"wrote {release.config.project} {release.version} notes to {out}")
        else:
            print(RENDERERS[args.output_format](release), end="")
        return 0
    except Refusal as refusal:
        print("refused:", file=sys.stderr)
        for problem in refusal.problems:
            print(f"- {problem}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
