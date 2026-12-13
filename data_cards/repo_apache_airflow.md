# repo_apache_airflow

- Source: https://github.com/apache/airflow
- Licence: Apache-2.0 (checked 2026-12-13). This covers the project's code, not the issue text.
- Used for: A,B,D
- Tier: 1 (see data/registry.yaml)
- Stored in git: issue IDs, splits, metrics only
- Private (gitignored): raw issue text
- Class labels: bug=`kind:bug`; feature=`kind:feature`; question=none; docs=`kind:documentation`
- Duplicate signal: label `duplicate` plus comments
- Survey counts (2026-12-13): closed: bug 8,613; feature 3,142; question 0; docs 591; dup 225 (119 pairs found with a usable original)
- Label mapping: scripts/data/label_map.json (`enhancement`-style labels map to the `feature` class)
- Known issues: Questions go to GitHub Discussions, so task A has 3 classes here. Per Airflow's contributing docs, questions go to GitHub Discussions. For classes, ignore `provider:docker` and `Stale Bug Report`. `priority:critical` is a real priority label: not a class, but keep it as a signal for task D.
- Planned checks (Week 2): drop multi-label issues; hand-check about 50 sampled pairs; pair counts above are screening estimates.
