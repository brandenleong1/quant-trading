# quant-trading

Systematic trading research and Alpaca paper execution, starting with daily bars for liquid US ETFs.

## Setup

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
```

## Data

Downloads run on the machine with the keys. Store them once in the OS keyring (KWallet or GNOME Keyring, through the
Secret Service; on KDE Plasma, turn on the Secret Service in the KDE Wallet settings), then download:

```sh
secret-tool store --label="Alpaca paper key ID" service alpaca-paper username key-id
secret-tool store --label="Alpaca paper secret" service alpaca-paper username secret
secret-tool store --label="Tiingo API key" service tiingo username api-key
python scripts/download_data.py
```

Each run adds a snapshot under `data/raw/`. Market data stays out of Git: this repository is public, and the providers'
terms don't allow sharing it.

## Docs

- [AGENTS.md](AGENTS.md): hard rules, commands, scope, and how changes are made
- [docs/layout.md](docs/layout.md): where things live, and the import rules between packages
- [docs/style_guide.md](docs/style_guide.md): how code is structured, including the lookahead rules
- [docs/pr_guidelines.md](docs/pr_guidelines.md): how to open, test, and merge a PR
