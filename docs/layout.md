# Layout

Where things live, and the import rules the architecture depends on. The roadmap's deliverables (D1–D7) build these in
order, so some may not exist yet.

## Top Level

```
quant-trading/
  python/quant/    # the library (below)
  scripts/         # entry points: download data, run a backtest, run a paper session, and build a report
  experiments/     # one NNN_name/ per experiment: its config, success criteria, and report
  config/          # YAML settings (development.yaml, paper.yaml, and risk_limits.yaml), never secrets, and
                   # explained_rows.yaml: why each row the data checks flag is all right
  tests/           # unit/, integration/, and backtest/
  docs/            # this file, the style guide, and the PR guidelines
  .github/         # CI and PR policy: workflows, rulesets, the PR template, and pr-automation.json
  tools/           # the PR tools (Node, no dependencies): check-pr, merge-pr, and github-setup
  cpp/             # deferred until a profile asks for it: include/, src/, and bindings/
  data/            # generated locally and gitignored: raw/ snapshots, then processed/ and features/
  reports/         # generated locally and gitignored
```

## The Library

```
python/quant/
  config.py        # settings from config/*.yaml, checked as they're read
  credentials.py   # the providers' and broker's keys, from the OS keyring
  data/            # daily.py (what to download), storage.py (raw snapshots), providers/ (alpaca, tiingo, fred),
                   # calendar.py (trading days), quality.py and comparison.py (checks), quality_report.py,
                   # cash.py (what cash earned)
  research/        # statistics and signals over stored data
  strategies/      # data -> target positions
  risk/            # approves, constrains, or rejects targets and orders
  backtest/        # simulates strategies under explicit costs and timing; performance.py measures the results
  execution/       # the broker interface, the Alpaca adapter, order management, and reconciliation
  monitoring/      # metrics and alerts
```

A raw snapshot is one download, as the provider returned it, and is never changed:
`data/raw/<source>/<dataset>/<version>/`, with a Parquet file per table and a `manifest.json` (what was asked for, when,
and each table's rows, dates, and SHA-256). The version is the retrieval time in UTC, so the newest sorts last.

A paper session runs data → strategies → risk → execution: strategies say what they'd like to hold, risk decides what's
allowed, and execution makes the broker's positions match.

## Import Rules

Dependencies only point down, and the arrows never loop
([style guide 2.5](style_guide.md#25-package-and-directory-structure)). Here that means:

- **`data/` imports nothing else from `quant`.**
- **`strategies/` never imports `risk/`, `execution/`, or `backtest/`.** A strategy returns targets; it can't approve
  or place an order.
- **`risk/` never imports `strategies/`.** It judges targets without knowing which strategy made them.
- **Only `data/providers/alpaca.py` and `execution/alpaca_broker.py` import `alpaca`.** Everything else uses the
  snapshots and the broker interface.
- **Library code doesn't read `sys.argv`, the environment, or the keyring.** The entry points in `scripts/`,
  `config.py`, and `credentials.py` do, and pass what they read in.

## Tests

- **`tests/unit/`** mirrors the package path: `tests/unit/backtest/test_engine.py` tests `quant/backtest/engine.py`.
- **`tests/integration/`** runs several packages together, or against a real service. Tests marked `live` talk to the
  real providers with the keys in the keyring, so they run only on the experiment machine (`pytest -m live`).
- **`tests/backtest/`** holds the end-to-end backtest checks: no lookahead, accounting against hand-worked examples,
  and buy-and-hold matching the baselines.
