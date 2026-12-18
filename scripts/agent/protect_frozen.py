"""Block commits that modify or delete files already frozen under splits/<version>/."""

import subprocess
import sys


def blocked(name_status: str) -> list[str]:
    bad = []
    for line in name_status.splitlines():
        status, *paths = line.split("\t")
        if not status or status[0] == "A" or not paths:
            continue
        path = paths[0]
        if path.startswith("splits/") and path.count("/") >= 2:
            bad.append(f"{status[0]} {path}")
    return bad


def main() -> int:
    cmd = ["git", "diff", "--cached", "--name-status"]
    out = subprocess.run(cmd, capture_output=True, text=True, check=True).stdout  # noqa: S603
    bad = blocked(out)
    for item in bad:
        print(f"frozen: refusing to change {item}; create a new version folder instead")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
