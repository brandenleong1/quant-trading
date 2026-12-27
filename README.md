# quant-trading

Systematic trading research and Alpaca paper execution, starting with daily bars for liquid US ETFs.

## Setup

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
```

## Docs

- [AGENTS.md](AGENTS.md): hard rules, commands, scope, and how changes are made
- [docs/layout.md](docs/layout.md): where things live, and the import rules between packages
- [docs/style_guide.md](docs/style_guide.md): how code is structured, including the lookahead rules
- [docs/pr_guidelines.md](docs/pr_guidelines.md): how to open, test, and merge a PR
