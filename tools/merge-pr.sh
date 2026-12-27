#!/usr/bin/env bash
# Merges a pull request from the command line, as an alternative to GitHub's Merge button, with the PR's URL as the
# commit body (merge.method in .github/pr-automation.json; for squash and merge commits: the PR title, a blank line,
# then the PR's URL). Refuses if the title doesn't pass tools/check-pr.mjs, or if the PR's head moved since you looked.
# GitHub refuses it until the ruleset's required checks pass: nobody has a bypass.
# Differs from the template in dotfiles/github: no --admin.
#
# Deleting the merged branch (--delete-branch) makes GitHub move the PRs stacked on it to the default branch.
#
#   tools/merge-pr.sh 12
set -euo pipefail
cd "$(dirname "$0")/.."
pr=${1:?usage: tools/merge-pr.sh <pr-number>}
[[ "$pr" =~ ^[0-9]+$ ]] || { echo "error: the PR is a number" >&2; exit 2; }

method=$(node tools/pr-config.mjs get merge.method)
title=$(gh pr view "$pr" --json title --jq .title)
url=$(gh pr view "$pr" --json url --jq .url)
head=$(gh pr view "$pr" --json headRefOid --jq .headRefOid)

node tools/check-pr.mjs --title "$title"
case "$method" in
	squash) gh pr merge "$pr" --squash --delete-branch --match-head-commit "$head" --subject "$title" --body "$url" ;;
	merge)  gh pr merge "$pr" --merge --delete-branch --match-head-commit "$head" --subject "$title" --body "$url" ;;
	rebase) gh pr merge "$pr" --rebase --delete-branch --match-head-commit "$head" ;;
	*) echo "error: unknown merge.method $method" >&2; exit 2 ;;
esac
