# Contributing

## Quick start

```bash
git clone https://github.com/s7g4/ledger-sentinel.git
cd ledger-sentinel
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
pre-commit install
```

## Before opening a PR

```bash
make lint            # ruff check
make format-check    # ruff format --check
make type-check       # mypy
make test             # pytest
make audit            # pip-audit against requirements.txt/requirements-dev.txt
```

All five run in CI on every push and pull request, along with a Docker
build check.

## Full guide

For code layout conventions, how to add a new anomaly rule or classification
category, and how to build the documentation site locally, see the
[Contributing chapter](https://s7g4.github.io/ledger-sentinel/contributing.html)
of the docs (source at [`book/src/contributing.md`](book/src/contributing.md)).
