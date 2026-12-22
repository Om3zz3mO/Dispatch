# Dispatch: instructions for coding agents

Dispatch receives GitHub webhooks, triages issues, suggests duplicates, drafts actions for a human to approve in Slack, and investigates failed CI runs. See `docs/architecture.md` for the decisions and their costs.

## Commands (run before every commit)

    source .venv/bin/activate
    bash scripts/agent/check.sh

That runs `ruff check .`, `ruff format --check .`, `mypy`, `pytest` (network disabled except localhost) and the agent-file check. To fix formatting: `ruff format src tests scripts/agent`.

## Setup (fresh clone)

    python3 -m venv .venv && source .venv/bin/activate
    pip install -e ".[dev,data]"
    cp .env.example .env
    docker compose up -d --wait
    bash scripts/agent/check.sh

- Tests need the Postgres container. If many tests error, start it (`docker compose up -d --wait`); that is not a code bug. Tests create their own `dispatch_test` database and run the migrations themselves.
- To run the gateway: `alembic upgrade head`, then `uvicorn dispatch.gateway:app --port 8000`. Replay a payload with `python scripts/replay.py tests/fixtures/issues_opened.json`.
- `DISPATCH_WEBHOOK_SECRET` comes from a Codespaces secret or `.env` (`openssl rand -hex 32`). An empty or missing secret makes the gateway refuse everything. Never print it, paste it or commit it.

## Layout

- `src/dispatch/`: the package. `tests/`: pytest tests, no network.
- `data/registry.yaml`: every data source, its licence and tier. `data_cards/`: one card per source.
- `scripts/data/`: one-off collection and survey scripts. They are excluded from ruff and mypy.
- `scripts/data/label_map.json`: the exact labels per repo for the four classes. It is the only place the class mapping lives.
- `splits/`: ID lists and hashes. `evals/`: models.yaml, cases and reports. `notebooks/`: Kaggle training notebooks that import the package.
- `docs/`: architecture and notes. `docs/agent-mistakes.md`: log of agent errors.

## Rules

1. Never commit secrets or read values from `.env`. Variable names are in `.env.example`.
2. Never commit raw issue text, CI logs, model weights or anything under `data/` except `data/registry.yaml`. Test fixtures must be synthetic.
3. Tests must not use the network. Model calls go through the LLM adapter and use recorded responses.
4. Once a split or an eval case file is frozen (hash recorded in `splits/` or `evals/`), do not edit it; make a new version folder instead. A pre-commit hook and tests/test_frozen_splits.py enforce this for `splits/`.
5. Do not tune on a test set. Each test set is run once, with intervals, and the sample size is reported.
6. GitHub writes go through the GitHub App on `dispatch-sandbox` only, after human approval, and are audit-logged.
7. Class names are bug, feature, question, documentation. The label `enhancement` maps to feature.
8. Check `data/registry.yaml` before making claims about a dataset. Do not state a licence, count or date that is not recorded there.
9. Add a dependency only when asked. Keep type hints on everything under `src/` and `tests/`.
10. Small commits. The message says what was added or changed, with no week or step prefixes. Do not rewrite history on `main`.
11. When a command fails or you make a mistake, say so plainly and tell the user so they can add it to `docs/agent-mistakes.md`.
12. In committed JSONL name id fields `uid` or `item`, never `key`, `token` or `secret`: gitleaks' generic rule flags high-entropy values under such names.

## Status

Done: project skeleton, CI, Postgres queue, signed webhook gateway, replay script. Next: data collection, splits and baselines.

### Windows notes

- Use Git Bash. Run tools as `python -m <tool>`, because some PCs block generated `.exe` launchers.
- If Windows Application Control blocks compiled packages: `python -m pip install --no-binary mypy --force-reinstall mypy`; `python -m pip uninstall -y psycopg-binary`; set `DISABLE_SQLALCHEMY_CEXT_RUNTIME=1`; put PostgreSQL's `bin` folder (it holds `libpq.dll`) on PATH.
- Install PostgreSQL 16 natively and create the role: `CREATE ROLE dispatch LOGIN CREATEDB PASSWORD 'dispatch_dev_only'; CREATE DATABASE dispatch OWNER dispatch;`
