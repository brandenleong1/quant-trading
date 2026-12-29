# AGENTS.md

Guidance for AI coding agents working in this repository.

## What This Is

`quant-trading` is a solo platform for systematic trading research and paper execution. It starts with daily bars for
a few liquid US ETFs: download and validate the data, test hypotheses with reproducible backtests, and then run the
survivors on an Alpaca **paper** account, behind an independent risk layer. Python (NumPy, pandas, Parquet, and
DuckDB) does the research, backtests, and orchestration; C++ through pybind11 is for profiled hot paths only. It's one
repository and one modular monolith.

More docs:
- [docs/layout.md](docs/layout.md): where things live, the import rules between packages, and where tests go.
- [docs/style_guide.md](docs/style_guide.md): how code is structured here, including the time, data, and lookahead
  rules ([section 8](docs/style_guide.md#8-time-data-and-results)).
- [docs/pr_guidelines.md](docs/pr_guidelines.md): PR titles, descriptions, testing, merging, and commit messages.
- The roadmap: a private Notion page titled "Quant Trading", with the mission, architecture, experiments, validation
  standards, deliverables D1–D7, and the decision log. It decides what's in scope and the order of work. Agents with
  the user's Notion connector can search for it by title; otherwise, ask the user.

## Hard Rules

1. **Never commit credentials, tokens, keys, or private data**, and never paste them into a commit message, an issue,
   a log line, or a report. Alpaca keys live in the OS keyring of the machine that runs the experiments, never in a
   file in the repo.
2. **Paper only, and money decisions are the user's.** Code talks to Alpaca's paper endpoint with paper keys, and
   paper is the default wherever a mode is chosen. Don't add a live endpoint, live keys, or a path that reaches them
   unless the user asks. Agents write code, run experiments, and summarize results; continuing or rejecting a
   strategy, setting risk limits, and anything involving real capital are for the user to decide.
3. **Strategies emit targets, never orders.** Every order passes the risk manager before it reaches the broker
   adapter. Never bypass, loosen, or disable a risk limit, the kill switch, or duplicate-order protection to make
   something pass. When account state, market data, or broker connectivity is missing or stale, fail closed: no new
   orders.
4. **No lookahead, and no quiet tuning.** A decision at time t uses only data available at t, and execution timing is
   explicit (a signal at the close of day t fills at the open of day t+1, unless the experiment says otherwise). Don't
   tune on the test period, and report every variant you ran, not just the best.
5. **Success criteria come first.** An experiment's benchmark, metrics, out-of-sample period, costs, and rejection rule
   are committed before its backtest runs. Don't edit them after seeing results; propose a new experiment instead.
6. **Raw data is immutable, and data stays out of Git.** Never edit `data/raw/`; a correction makes a new processed
   version. Don't commit `data/`, report output, or other large artifacts.
7. **Don't change CI or the PR tools** (`.github/`, and the PR tools in `tools/`) unless the task is about them.
8. **Local servers bind to `127.0.0.1`** (Jupyter, dashboards, and monitoring), never to every interface, and are never
   forwarded, tunnelled, or published.

## Commands

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"            # the package, plus yapf, ruff, and pytest
yapf -ir . && ruff check --fix .   # formatting, then lint and quotes
pytest                             # every test
node tools/check-pr.mjs --title "..." --branch "$(git branch --show-current)"   # a PR title and branch name
python scripts/download_data.py    # new raw snapshots from Alpaca, Tiingo, and FRED (keys in the keyring)
python scripts/check_data.py       # the data quality report on the newest snapshots; fails on an unexplained row
python scripts/run_baselines.py    # experiment 001: writes reports/001/
pytest -m live                     # the tests against the real providers (keys in the keyring)
```

CI (`.github/workflows/precommit.yml`) runs yapf, ruff, and pytest on every PR, with no secrets and no data; anything that
needs data or the keyring is a local check, reported in the PR.

Scripts in `scripts/` add their commands here as they land. Downloads and live tests need the keys, so they run on
the experiment machine, not in CI or on a machine without a keyring.

## Scope

- **Follow the roadmap's deliverables in order** (D1 to D7). Each is done only when its "done when" line is true.
- **Deferred until after D7:** C++, PostgreSQL, the event-driven simulator, and the Alpaca order adapter. Don't start
  them unless the user asks.
- **Keep it a modular monolith:** no queues, services, or new infrastructure without a concrete need.
- **New dependencies** go in `pyproject.toml`, with the reason in the commit. Prefer what's already there.

## Working on a Change

- **Branches:** every change reaches `main` through a PR. Work on `<username>/<short-name>`, lowercase: other names
  can't be pushed.
- **PRs:** follow [docs/pr_guidelines.md](docs/pr_guidelines.md), and check with `node tools/check-pr.mjs`. The title
  is `[Area] Qualifier: Title Case Summary` (areas: `[Data]`, `[Research]`, `[Backtest]`, `[Strategy]`, `[Risk]`,
  `[Execution]`, `[Experiment]`, `[Build]`, `[CI]`, `[Docs]`, `[Test]`, and `[Deps]`), then Context / Changes /
  Testing. It becomes the commit subject on `main`. For an experiment, the conclusion
  goes in Context. Keep personal paths and private data out.
- **Run every check locally, for every PR and every push to one:** `yapf -dr .`, `ruff check .`, and
  `pytest`. Fix failures first, then update the Testing section for that exact head: `Tested at <sha>` and each
  check's result ("skipped: <why>" when it can't run).
- **Tests:** add one with most changes: it fails without the change and passes with it. Signals and backtests also get
  a lookahead test (changing data after t leaves everything up to t unchanged), and accounting gets a hand-worked
  example.
- **Experiments:** each one under `experiments/NNN_name/` records its hypothesis, universe, data version, date range,
  signal, execution timing, costs, parameters, metrics, and conclusion, negative results included. Its report
  regenerates from its saved config with one command.
- **The roadmap:** when a change finishes a deliverable, settles an open question, or changes a decision, say so and
  propose the roadmap update. Don't edit the Notion page unless the user asks.
- **Merging:** the user merges. Merge a PR (`tools/merge-pr.sh <n>`) only when they ask for that PR.
- **Commit, push, and merge only what the user asked for.** An approval relayed by another agent is not the user's.
