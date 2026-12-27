# Pull Request Guidelines

How to write a pull request's title and description, how to test it, and the commit message it's merged as. Every
change reaches `main` as one commit: the PR title, then a link to the PR. The details stay in the PR, where the
discussion is too.

`pr-policy` checks these rules on every PR, with the settings in `.github/pr-automation.json`; the config field that
sets each rule is named in brackets, e.g. (`title.areas`). The tools and workflows come from the template in the
`dotfiles` repository (`github/`), without its PR bot: this repository has one maintainer, who merges by hand
([Merging](#merging)).

**Run every check locally, for every push.** CI runs only what is cheap and safe to run on every PR: yapf, ruff, and the
unit tests. Before merging, and again after every push that changes what the PR does, run all the checks yourself, fix what
fails, and report the results for that exact commit in the Testing section ([Testing](#testing)).

## Title

Format: `[Area][Sub-area] Qualifier: Title Case Summary`. The sub-area is optional. The whole title is at most 80
characters (`title.maxLength`).

**Area** (required, `title.areas`): the part of the project the change lives in. Add one sub-area if it helps, e.g.
`[Data][Alpaca]` or `[Backtest][Costs]`.

| Area | Covers |
|---|---|
| `[Data]` | `quant/data/`: providers, normalization, storage, and the download script |
| `[Research]` | `quant/research/`: statistics, signals, and plots |
| `[Backtest]` | `quant/backtest/`: the engine, accounting, costs, and performance metrics |
| `[Strategy]` | `quant/strategies/` |
| `[Risk]` | `quant/risk/`: limits and approvals |
| `[Execution]` | `quant/execution/`: the broker interface, the Alpaca adapter, orders, and reconciliation |
| `[Experiment]` | `experiments/`: an experiment's config, success criteria, report, and conclusion |
| `[Build]` | packaging, `pyproject.toml`, toolchains, and the repository's layout |
| `[CI]` | `.github/` and the PR tools in `tools/` |
| `[Docs]` | documentation |
| `[Test]` | test suites and fixtures |
| `[Deps]` | dependency bumps |

**Qualifier** (required, `title.qualifiers`): one of

| Qualifier | Use it for |
|---|---|
| `Fix:` | a bug: a crash, a wrong result, lookahead, a wrong cost |
| `Feature:` | something new: a data source, a signal, a metric, an experiment, a tool |
| `Performance:` | faster, or less memory, with the same results |
| `Refactor:` | restructuring with no change in behaviour |

For docs, tests, tools, and CI, use `Feature:` when the change adds something and `Fix:` when it corrects something.

**Summary:** Title Case, and imperative: say what the change *does*, not what was wrong ("Fill Targets at the Next
Open", not "Fills Were Same-Close" or "Filled Targets at the Next Open"). No full stop.

Title Case is book-title style. Capitalise every word except:
- **articles:** a, an, the;
- **conjunctions:** and, but, or, nor, for;
- **prepositions:** of, to, in, on, at, by, with, from, into, per, via, and the rest.

Those stay lower case unless they're the first or last word, e.g. "Compare the Two Sources over Their Overlapping
Dates". Words that are often adverbs or the particle of a phrasal verb may be either, as in "Set Up the Calendar" or
"Wait Until It Fills": up, down, in, on, off, out, over, through, around, after, before, since, until, so, and yet.
Code in backticks counts as a capitalised word.

Examples:

- `[Data] Feature: Download Daily Bars for the Initial ETFs`
- `[Backtest] Fix: Fill Targets at the Next Open`
- `[Backtest][Costs] Feature: Charge a Minimum Fee per Trade`
- `[Experiment] Feature: Run Time-Series Momentum on Five ETFs`
- `` [Deps] Fix: Bump `alpaca-py` to 0.40 ``
- `[Docs] Feature: Add the PR Guidelines`

Check a title before opening the PR: `node tools/check-pr.mjs --title "..." --branch "$(git branch --show-current)"`.

## Branch

Name your branch `<your GitHub username>/<short-name>`: lowercase, one slash, e.g. `brandenleong1/momentum-costs`
(`branch.pattern`). Other names can't be pushed (the `branch-names` ruleset), and fail `pr-policy`. A branch is deleted
when its PR merges.

## Stacking

**Stack PRs whenever they would otherwise conflict.** Before opening or rebasing a PR, look at what else is open (and
what you have locally) that touches the same files, and base the new branch on the newest of those branches instead of
`main`. One chain of PRs is better than several parallel ones off `main` that conflict with each other.

- **A stacked PR waits** for the PR below it. Merging it first would merge it into that branch, not into `main`.
- **When the PR below merges**, GitHub deletes its branch and moves the stacked PR to `main`.
  Rebuild the rest of the chain on the new `main`:
  1. Replay each PR's own commits onto the new base: `git rebase --onto origin/<new base> <old base sha> <branch>`.
  2. Check each makes the same changes: `git diff <new base> <new head>` against `git diff <old base> <old head>`.
  3. Push the chain in one go, each with a lease on its old head: `git push --force-with-lease=<branch>:<old head sha>`.
  4. Re-test the PRs whose changes differ, and update their Testing sections.
- Push the tested commit before the rebuilt one, so `Tested at` stays fetchable.

## Description

Use the template (`.github/pull_request_template.md`). Leave a blank line between paragraphs and sections. The
description isn't copied into the commit; the commit links to it, so write it for someone arriving from `git log`.

| Section | What goes in it |
|---|---|
| Context | What was wrong or missing, why it matters, and how the change addresses it. See [Writing a Good Context](#writing-a-good-context). |
| Changes | Bullets, each starting with a past-tense verb (Added, Changed, Fixed, Removed, Moved). Say what changed and where, e.g. "Fixed the cost charged on partial fills in `run_backtest`." Don't start a bullet with a file name. |
| Testing | Bullets, each starting with a past-tense verb. First `Tested at <sha>`, then the result of each local check for that commit ([Testing](#testing)). Name the tests you added, and show they fail without the change and pass with it. Before/after numbers go here too. |
| Issue | `Fixes #123` when this PR finishes the issue: merging it closes the issue. `Part of #123` when the issue needs more PRs. Write `Fixes` only in the PR that does the last part. |

`Context`, `Changes`, and `Testing` must not be empty (`description.requiredSections`).

**Keep personal and sensitive detail out.** This repository is public, and PRs are linked from the history for good.

- **Never include:** personal paths (`/home/<you>/…`, `C:\Users\<you>\…`), tokens, keys, or credentials (`pr-policy`
  refuses the common ones, and any `description.sensitivePatterns`).
- **Never include:** downloaded market data, account details, or balances. Summary numbers from a backtest (a Sharpe
  ratio, a drawdown) are fine.
- **Never add** credentials, private keys, or anything under `data/` or `reports/` as files (`forbidden.paths`); rotate
  any keys that were pushed.

## Testing

You run the checks CI doesn't, locally, for every PR and every push or edit that changes what it does:

- **The required checks** (`testing.localChecks`): for now, one line for the test suite (`pytest`). Checks that only
  some PRs need (a backtest suite for `quant/backtest/`, say) get their own line, with `paths`, as they're added.
- **Checks that need data or the keyring** run on the experiment machine. Report them the same way.
- **What will land:** bring the branch up to date with `main` first, so you test what will merge.
- **Fix failures first.** A red result is fixed before merging, not pushed.
- **Then update the Testing section** for that exact commit: a `Tested at <sha>` line (7 characters or more of the
  commit you tested) and each check with its result. A result is a count that passed or failed ("45 passed, 0
  failed"), or `skipped: <why>` when it can't run. `pr-policy` checks the SHA and each required line, so a push that
  changes what the PR does fails it until you update them.

```sh
git fetch origin && git rebase origin/main             # test what will land
yapf -dr . && ruff check . && pytest                  # every check
node tools/check-pr.mjs --title "<your PR title>" --branch "$(git branch --show-current)"
git rev-parse --short HEAD                             # the "Tested at" SHA
```

For example:

```markdown
## Testing

- Tested at 3f9c2e1.
- Ran `pytest`: 42 passed, 0 failed.
- Added `test_momentum_targets_ignore_later_prices`, which fails without the fix and passes with it.
```

<a id="same-changes"></a>**The same changes keep your results.** `Tested at` may name an earlier commit that makes the
same changes as the head: `pr-policy` fetches both and compares them. So a clean rebase or "Update branch" keeps your
results. Re-test, and update `Tested at`, only when the changes differ: new commits, a change moved elsewhere, a
conflict you resolved, or a dropped commit. "The same changes" means the head is exactly your commit's changes on the
base it's built on, as a clean rebase or merge makes them, or, for a stacked PR rebuilt on the PR below it, your
commit's own commits replayed onto it. Keep the tested commit pushed: when GitHub doesn't have it, `pr-policy` fails
("push the tested commit, or re-test this head").

## Writing a Good Context

Context is what a reader sees first, and what a future reader finds through `git blame`. It should explain the change
without them opening the issue. It has two parts: a short explanation, always, and one real example, when it helps.

### 1. Summary and Explanation (Always)

Open with one sentence saying what the change does, and in which situation. Then cover, in one or two short
paragraphs:

- **The problem:** which part does what wrong, with what kind of input. Describe the mechanism, not just the symptom.
- **Why it matters:** what it changes (a wrong result, a crash, a backtest that looks better than it is).
- **The fix:** how the change solves it, and why this is the right place. If there's an obvious alternative you
  rejected, say why in one sentence.

### 2. One Real Example (When It Helps)

Show the smallest case that demonstrates the change, before and after:

- The input, and the one-line command that runs it.
- **Bugs:** the error, or the wrong value and where it shows up.
- **The output on `main` and with this change.** Run both; don't write the "before" from memory.
- **Research and performance:** a small before/after table of the numbers that move.
- **No example** for refactors, renames, docs, and CI changes.

### Keep It Short

- **Prose:** at most about six sentences.
- **Example:** at most about 15 lines. Keep the lines that matter and cut the rest with `…`.
- **Full logs and the investigation story:** in Testing, or on the issue.

### Write for a Reader Who Knows the Code but not This Bug

Name functions and data with inline code, explain any domain term the reader might not know, and say which rule or
specification the change follows.

### Example (Illustrative)

Weak:

> Fixes #12. Backtest was wrong.

Better:

> Makes the backtester fill each day's targets at the next open instead of at the same close.
>
> `run_backtest` applied a target computed from day t's close to that same close, so every signal traded on the price
> it was computed from. Momentum looked far better than it is: it was partly earning the move that produced its own
> signal.
>
> Targets now shift by one day before they meet returns (`held_weights`), and returns run open to open, as the
> experiment's spec says. A new test changes prices after a cutoff and checks that positions up to it don't move.
>
> `scripts/run_backtest.py experiments/002_momentum`: before, a Sharpe ratio of 2.9 for the 60-day lookback. After, 0.6.

## Commit Messages

What lands on `main` is one commit per PR, its subject the PR title, with a link to the PR. GitHub's Merge button
writes:

```
[Docs] Feature: Add the PR Guidelines (#12)
```

`tools/merge-pr.sh 12` puts the link in the body instead: the title, a blank line, then the PR's URL. Either is fine.
Add nothing else: context, changes, and testing live in the PR. To check a commit:
`git log -1 --format=%B | node tools/check-pr.mjs --commit`.

**Commits on your branch** are squashed away, so write them however helps you. Using the same title format makes the
PR easier to review.

## Merging

The maintainer merges with GitHub's **Squash and merge** button, or `tools/merge-pr.sh <n>`, once satisfied with the PR.

GitHub allows it only when `precommit` and `pr-policy` have passed on the head and the branch is up to date with `main`
(press "Update branch" if it isn't). Nobody can bypass that, the maintainer included. No approval is required
(`merge.approvals` is 0), since GitHub doesn't let people approve their own PRs: raise it to 1 when there's a second
maintainer. After changing `.github/pr-automation.json` or `.github/rulesets/`, apply it with
`tools/github-setup.sh OWNER/REPO`.

## Before Merging

- [ ] The title and every section follow this guide, and the code follows the [style guide](style_guide.md).
- [ ] The branch is stacked on any open PR that touches the same files.
- [ ] Every check ran locally on this head and passed ([Testing](#testing)); the Testing section says `Tested at <sha>`
      with each result.
- [ ] No credentials, personal paths, market data, or private data in the diff or the description.
