# Contributing

Use Python 3.11 and a project-local virtual environment. Install `requirements-dev.txt` and Google Chrome. Node is needed for the JavaScript syntax checks. Run commands below from the repository root with the virtual environment active.

```sh
python -m pip check
python -m ruff check .
python -m ruff format --check .
node --check static/app.js
node --check static/workspace.js
python -m scripts.verify --full
python -m scripts.package
```

Run a single example with `python -m unittest tests.integration.test_flows.Flows.test_rainy_day_in_pune_and_refinements`. HTTP cases share a single FastMCP lifespan. Standalone browser checks go in `tests/e2e/`. Use `python -m scripts.verify` for just the restart and persistence smoke test. Never run concurrency tests or fault injection against a live customer service.

Keep `app.py` a stable ASGI entry. Add tool contracts in `twiggy/commerce.py` and register them once in `twiggy/mcp_server.py`. Keep price, permissions and explicit checkout consent out of embedding scores. Code that writes a cart must preserve revision checks, rollback and the current spending limit. Add a regression for the user-visible outcome and update the [test map](documentation/tests.md).

Source snapshots are built from an allowlist under `dist/`. The package command verifies original input hashes and local Markdown links. Only reviewed screenshots from synthetic sessions go in `documentation/images/`. Raw reports, databases, archived builds, secrets and environment-specific configuration stay local. Keep `metrics/` limited to reviewed, anonymous measurements. Do not edit the supplied catalogue, shrink the test set or change thresholds to make a run pass.

The [CI workflow](.github/workflows/quality.yml) runs checks and a container build. It has read-only repository permissions, no cloud credentials and no deployment step. Review changes in focused commits and record the tests, remaining limitations and any AI assistance before publication.
