#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
ruff check .
ruff format --check .
mypy
pytest
python3 scripts/agent/check_agent_files.py