# repo_scikit_learn_scikit_learn

- Source: https://github.com/scikit-learn/scikit-learn
- Licence: BSD-3-Clause (checked 2026-12-13). This covers the project's code, not the issue text.
- Used for: A,D
- Tier: 1 (see data/registry.yaml)
- Stored in git: issue IDs, splits, metrics only
- Private (gitignored): raw issue text
- Class labels: bug=`Bug`; feature=`New Feature` + `Enhancement`; question=`Question`; docs=`Documentation`
- Duplicate signal: none usable. No duplicate label; only 2 native and 3 comment matches in the latest 300 closed issues, so excluded from task B.
- Survey counts (2026-12-13): closed: bug 2,188; feature 1,334; question 119; docs 1,424
- Label mapping: scripts/data/label_map.json (`enhancement`-style labels map to the `feature` class)
- Known issues: Question class is small.
- Planned checks (Week 2): drop multi-label issues; hand-check about 50 sampled pairs; pair counts above are screening estimates.
