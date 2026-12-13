#!/usr/bin/env bash
# Download external datasets for Dispatch. Safe to rerun; skips files that exist.
set -euo pipefail
OUT=data/external
mkdir -p "$OUT/nlbse24" "$OUT/logchunks" "$OUT/gitbugs"
HASHES="$OUT/hashes.txt"; : > "$HASHES"

# --- NLBSE'24 (no LICENSE file; evaluation only, never redistribute) ---
for s in train test; do
  f="$OUT/nlbse24/issues_$s.csv"
  [ -s "$f" ] || curl -fL "https://raw.githubusercontent.com/nlbse2024/issue-report-classification/main/data/issues_$s.csv" -o "$f"
  head -c 200 "$f" | grep -qi "<html" && { echo "got HTML instead of CSV: $f"; exit 1; }
  echo "$(sha256sum "$f")" >> "$HASHES"
done

# --- LogChunks (Zenodo 3632351, CC-BY-4.0) ---
Z="$OUT/logchunks/LogChunks.zip"
[ -s "$Z" ] || curl -fL "https://zenodo.org/records/3632351/files/LogChunks.zip?download=1" -o "$Z"
got=$(md5sum "$Z" | cut -d' ' -f1)
[ "$got" = "aafa45079bdae44e340f4474ca5c4340" ] || { echo "LogChunks md5 mismatch: $got"; exit 1; }
echo "md5 ok: $got"
[ -d "$OUT/logchunks/LogChunks" ] || unzip -q "$Z" -d "$OUT/logchunks/"
echo "$(sha256sum "$Z")" >> "$HASHES"

# --- GitBugs (CC-BY-4.0 per README) ---
echo "GitBugs repo size (KB): $(gh api repos/av9ash/gitbugs --jq .size)"
if [ ! -d "$OUT/gitbugs/repo" ]; then
  git clone --depth 1 https://github.com/av9ash/gitbugs "$OUT/gitbugs/repo"
fi
echo "gitbugs commit $(git -C "$OUT/gitbugs/repo" rev-parse HEAD)" >> "$HASHES"

echo; cat "$HASHES"
echo; ls -lh "$OUT/nlbse24"; du -sh "$OUT"/*