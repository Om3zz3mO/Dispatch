# Tooling

Every tool, why it is used, its free limit and the date the limit was checked. "Per plan" means the figure comes from the project plan and has not been checked yet. Limits change, so each row needs its own date.

| Tool | Why | Free limit | Checked |
|---|---|---|---|
| GitHub Codespaces | dev environment | per plan: 120 core-hours and 15 GB-month a month; use the 2-core machine | TODO |
| GitHub Actions and Pages | CI and docs | per plan: free for public repos on standard runners | TODO |
| GitHub App and webhooks | issue events, write-back to the sandbox repo | free | TODO |
| Kaggle notebooks | GPU training (T4) | per plan: about 30 GPU-hours a week, sessions up to about 12 hours | TODO |
| Hugging Face Hub and `datasets` | dataset download (CI-Repair), private storage | free tier; check storage limits | TODO |
| Google AI Studio (Gemini) | LLM baseline and app | free tier with rate limits | TODO |
| Groq | LLM baseline | free tier with rate limits | TODO |
| GitHub Models | LLM baseline | free tier with rate limits | TODO |
| OpenRouter (free models only) | LLM baseline | free models only, with rate limits | TODO |
| Slack free workspace, Bolt, Socket Mode | approvals | free workspace limits | TODO |
| Copilot Free, Gemini CLI, Aider | free-phase coding agents | free tiers; limits change | TODO |
| Claude Code via Claude Pro | paid-phase coding agent (the only paid item, one month) | paid; confirm what Pro includes | TODO |
| Python, FastAPI, Pydantic, SQLAlchemy, Alembic, httpx, tenacity, structlog | backend | open source | n/a |
| PostgreSQL in Docker | database and queue | open source | n/a |
| ruff, mypy, pytest, pytest-cov, pytest-socket, pre-commit, gitleaks, pip-audit, sqlfluff | quality gates | open source | n/a |
| Docker, kind, kubectl, kubeconform, hadolint, Terraform (validate only), tflint | infra checks | open source; Terraform is never applied | n/a |
| Prometheus, promtool, Grafana OSS, OpenTelemetry | observability | open source | n/a |
| PyTorch, transformers, sentence-transformers, scikit-learn, rank_bm25 | models and baselines | open source | n/a |
| gh CLI, jq, pandas, openpyxl | data collection and checks | open source | n/a |

## Notes

- Model weights are stored privately (Kaggle), not published. Dataset licences are in `data/registry.yaml`.
- Do not add a payment method to Codespaces: at quota it blocks, it does not bill.
- Heavy jobs (kind, evals, Terraform checks) run in Actions or Kaggle, not in the Codespace.
