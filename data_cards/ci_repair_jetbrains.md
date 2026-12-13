# ci_repair_jetbrains

- Source: https://huggingface.co/datasets/JetBrains-Research/lca-ci-builds-repair (Long Code Arena, JetBrains Research). Revision: ebf12dad7a97c3c0cdc38705403d8bc8ddde47dc. test.jsonl sha256: 1ba2bff86f6379da309d5970a33fdf20d3675029606696cdbb0a7012cec4fe0d.
- Licence: none stated for the dataset (checked 2026-12-13). The card says source repos are permissive (MIT, Apache-2.0, BSD) and datapoints can be removed on request. Terms of use on the Long Code Arena page still to read. Private, evaluation only, never redistributed.
- Used for: C (evaluation only), Tier 1. About 40 of 68 cases, chosen in Week 4 for repo spread.
- Content: 68 failed GitHub Actions workflows from 29 Python repos; fields logs, diff, sha_fail, sha_success, changed_files, commit_link, commit_date, workflow, difficulty.
- Checks (2026-12-13): all 68 sha_fail commits resolve on GitHub; all rows have changed_files; 1 log over 300 KB (excluded by the size cap).
- difficulty: 0 (36 rows), 1 (7), 2 (19), 3 (6). The paper documents 1-3, so 0 is undefined; we do not use difficulty as a label.
- Ground truth: files touched by the fix (changed_files) for file-level hit@1. sha_fail is the failing commit, a proxy for the culprit (on pull-request branches it may not be the commit that introduced the problem).
- Caveats: Python only; every case was later fixed, so there are no no-culprit cases (those come from seeded cases); the dataset has no repositories, so code is fetched from GitHub at sha_fail.
- Stored in git: case IDs only. Raw logs and diffs stay private.
- Citation: Bogomolov et al., Long Code Arena: a Set of Benchmarks for Long-Context Code Models (arXiv:2406.11612).
