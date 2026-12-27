<!--
Title: [Area] Qualifier: Title Case Summary, e.g. "[Data] Feature: Download Daily Bars for the Initial ETFs".
See docs/pr_guidelines.md. Merged as one commit: this title, then a link to this PR. This repository is public: keep
personal paths, keys, credentials, market data, and anything private out.
-->

## Context

<!-- What was wrong or missing, why it matters, and how this fixes it. For a research change, the before/after numbers
     that move (and the experiment they come from). -->

## Changes

- <!-- Past-tense verb first: Added / Changed / Fixed / Removed / Moved ... -->

## Testing

<!-- Run every check locally on the head you push, and update this whenever a push changes what the PR does:
     pr-policy checks the "Tested at" line and each required check's result, and that the SHA is the head or a commit
     with the same changes (docs/pr_guidelines.md#testing). Checks that need downloaded data or the keyring run on the
     experiment machine: report them here too. -->
- Tested at <!-- git rev-parse --short HEAD -->
- Ran `pytest`: <!-- e.g. 42 passed, 0 failed -->
- <!-- Tests you added, and that they fail without the change. -->

## Issue

<!-- Fixes #123 -->

---

- [ ] Every check ran locally on this head and passed, and Testing says `Tested at <sha>` with the results
- [ ] No credentials, personal paths, market data, or private data in the diff or this description
