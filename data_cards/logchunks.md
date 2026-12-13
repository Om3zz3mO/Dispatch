# logchunks

- Source: https://zenodo.org/records/3632351 (v1.0.0, LogChunks.zip, MD5 aafa45079bdae44e340f4474ca5c4340, verified)
- Licence: CC-BY-4.0 (Zenodo page, checked 2026-12-13). Attribution: Brandt, Panichella, Zaidman, Beller, LogChunks, MSR 2020.
- Used for: C, evaluation only (Tier 1). 797 Travis CI logs from 80 repos in 29 languages.
- Structure: build-failure-reason/<Language>/<owner>@<repo>.xml, one Example per log with Log (path), Keywords, Category, Chunk.
- Supports: evidence match (does the cited part of the log overlap the labelled chunk) and the checker pass rate. Has no culprit commit, so it cannot score culprit hit@1.
- Caveats: Travis-era logs (collected 2018) differ from GitHub Actions logs. Consecutive builds of one repo are often near-identical, so we take one case per repo and dedupe by chunk text. Category meaning is not yet read from the paper.
- Marked real, log-only, Travis-era in every report.
- Stored in git: case IDs (log paths) in splits/logchunks_cases.json. Raw logs stay private.
