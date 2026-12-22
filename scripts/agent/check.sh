#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
python -m ruff check .
python -m ruff format --check .
python -m mypy
python -m pytest
python scripts/agent/check_agent_files.py
python scripts/data/verify_key_files.py
