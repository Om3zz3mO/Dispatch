# nlbse23

- Source: https://github.com/nlbse2023/issue-report-classification (public archive)
- Licence: AGPL-3.0 on the repo (checked 2026-12-13). No separate data licence seen. Do not copy their code into this repo.
- Used for: A (classification), Tier 1
- Content: about 1.4M labelled issues (bug, enhancement, question, documentation), English only, 90/10 train/test split. Fields: label, id, title, body, author association.
- Stored in git: ID lists, splits, metrics only. Raw text stays private.
- Official metric: micro-F1. We report macro-F1 and per-class F1 as well.
- Label mapping: `enhancement` maps to the `feature` class.
- Known issues: check for a repo column; without one we cannot split by repo or measure overlap with our 10 repos.
- Citation: Kallis et al., The NLBSE'23 Tool Competition (2023).
