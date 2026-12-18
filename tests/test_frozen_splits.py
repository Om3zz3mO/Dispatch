import hashlib
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
MANIFESTS = sorted((ROOT / "splits").glob("*/MANIFEST.json"))


@pytest.mark.parametrize("manifest", MANIFESTS, ids=lambda m: m.parent.name)
def test_frozen_files_match_manifest(manifest: Path) -> None:
    data = json.loads(manifest.read_text(encoding="utf-8"))
    for name, digest in data["files"].items():
        path = manifest.parent / name
        assert path.exists(), f"{name} is missing"
        assert hashlib.sha256(path.read_bytes()).hexdigest() == digest, (
            f"{name} changed after freezing"
        )
