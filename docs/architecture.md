# Architecture

## Pipeline

1. Ingest turns JSON, CSV, git log oneline, plain subjects, or record
   blocks into entries. Shape problems refuse with every problem
   listed, never a partial read.
2. Classify parses conventional commits, breaking footers, migration
   lines, labels, and security wording into one group per entry.
   Breaking outranks security, security outranks the commit type, and
   a feature that deprecates something moves to deprecations.
3. Prepare deduplicates by pull request, sha, then normalized title,
   cancels revert pairs inside the release, and applies excluded
   types. Nothing disappears silently: excluded entries carry reasons
   into every export.
4. Versioning applies the semantic versioning rules to the grouped
   result and states the reason in one sentence.
5. Summarize builds the three audience views from group counts and
   the first highlights in group order, so the same input always
   produces the same words.
6. Render writes Markdown, changelog, HTML, and JSON from the same
   release object. HTML escapes every title and ships no scripts.

## Decisions

- Deterministic rules over inference. A release note that changes
  between runs for the same history is worse than a plain one.
- Refusal over guessing for versions, conflicting shas, and empty
  results. A wrong version suggestion published to users costs more
  than a stopped command.
- Security grouping reads wording because security fixes often arrive
  typed as plain fixes. The keyword list stays narrow and named.
- Contributors come from author fields only. No identity merging:
  two spellings of one name stay two lines until config or history
  cleanup fixes the source.

## Tradeoffs

- Title quality bounds note quality. The other changes group makes
  weak titles visible instead of hiding them.
- Audience summaries share one highlight order. Per audience ranking
  is possible later without changing the pipeline shape.
