# logchunks

- Source: https://zenodo.org/records/3632351 (v1.0.0, LogChunks.zip, MD5 aafa45079bdae44e340f4474ca5c4340, verified)
- Licence: CC-BY-4.0 (Zenodo page, checked 2026-12-13). Attribution: Brandt, Panichella, Zaidman, Beller, LogChunks, MSR 2020.
- Used for: C, evaluation only (Tier 1). 797 Travis CI logs from 80 repos in 29 languages.
- Structure: build-failure-reason/<Language>/<owner>@<repo>.xml, one Example per log with Log (path), Keywords, Category, Chunk.
- Supports: evidence match (does the cited part of the log overlap the labelled chunk) and the checker pass rate. Has no culprit commit, so it cannot score culprit hit@1.
- Caveats: Travis-era logs (collected 2018) differ from GitHub Actions logs. Consecutive builds of one repo are often near-identical, so we take one case per repo and dedupe by chunk text. Category meaning is not yet read from the paper.
- Marked real, log-only, Travis-era in every report.
- Stored in git: case IDs (log paths) in splits/logchunks_cases.json. Raw logs stay private.

## Case selection (2026-12-13, scripts/data/logchunks_select.py)

- Match method: a chunk line counts as found if its letters and digits appear as a log line. 542 of 797 examples match fully, 52 at 80-99%, 35 at 50-79%, 168 below 50%. Only examples with at least 80% of lines found are eligible (my threshold).
- Excluded: 203 for low coverage, then 104 for logs over 300 KB. Eligible: 490 from 72 repos. This favours smaller, cleaner logs.
- Developer validation file: 143 builds, 131 judged valid. 74 eligible cases are validated; 17 of the 40 selected. Report the 40 and the 17 separately.
- Selected: 40 cases, one per repo, spread over 29 languages, deduped by chunk text. IDs in splits/logchunks_cases.json (log path, repo, language, validated flag, gold line range).
- Gold span: median 5 lines. Eligible logs: median 64,421 characters, max 299,357. The investigator needs a log cutter that keeps the gold lines.
- Category column: meaning not documented in the readme beyond "structural representation"; not used.
