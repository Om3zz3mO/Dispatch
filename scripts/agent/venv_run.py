"""Run a tool from the project's virtual environment, on Windows or Linux."""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BIN = ROOT / ".venv" / ("Scripts" if os.name == "nt" else "bin")


def main() -> int:
    tool, *args = sys.argv[1:]
    python = BIN / ("python.exe" if os.name == "nt" else "python")
    if not python.exists():
        print(f"venv_run: {python} not found; create the virtual environment first")
        return 2
    return subprocess.call([str(python), "-m", tool, *args], cwd=ROOT)  # noqa: S603


if __name__ == "__main__":
    sys.exit(main())
