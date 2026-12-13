# repo_pandas_dev_pandas

- Source: https://github.com/pandas-dev/pandas
- Licence: BSD-3-Clause (checked 2026-12-13). This covers the project's code, not the issue text.
- Used for: A,B,D
- Tier: 1 (see data/registry.yaml)
- Stored in git: issue IDs, splits, metrics only
- Private (gitignored): raw issue text
- Class labels: bug=`Bug`; feature=`Enhancement`; question=`Usage Question`; docs=`Docs`
- Duplicate signal: label `Duplicate Report` plus 'duplicate of #N' comments. Exclude `duplicated` (about the DataFrame method, not issue duplicates; confirm by opening a few).
- Survey counts (2026-12-13): closed: bug 8,864; feature 3,337; question 1,714; docs 2,601; dup 1,136 (about 65% of the latest 300 had a usable original)
- Label mapping: scripts/data/label_map.json (`enhancement`-style labels map to the `feature` class)
- Known issues: Cleanest label scheme of the set.
- Planned checks (Week 2): drop multi-label issues; hand-check about 50 sampled pairs; pair counts above are screening estimates.
