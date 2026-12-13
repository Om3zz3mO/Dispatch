# repo_home_assistant_core

- Source: https://github.com/home-assistant/core
- Licence: Apache-2.0 (checked 2026-12-13). This covers the project's code, not the issue text.
- Used for: B,D
- Tier: 1 (see data/registry.yaml)
- Stored in git: issue IDs, splits, metrics only
- Private (gitignored): raw issue text
- Class labels: bug=`bug`; feature=`feature-request` + `enhancement` + `new-feature`; question=`question`; docs=`documentation` + `docs-missing` (about 18)
- Duplicate signal: label `duplicate` only. `potential-duplicate` is a bot guess, so keep it out or in a separate flagged bucket.
- Survey counts (2026-12-13): closed: bug 218; feature 650; question 265; docs 18; dup 162 (95 pairs found with a usable original)
- Label mapping: scripts/data/label_map.json (`enhancement`-style labels map to the `feature` class)
- Known issues: Type labels look sparse: the four class counts sum to about 1,150 (overlaps not removed) against 74,803 closed issues in my survey. This is a survey observation, not an independently verified fact. Not used for task A. `integration: *` is a family of component labels, not issue types. The `docker` label is unchecked: confirm its meaning from the full label export before excluding it.
- Planned checks (Week 2): drop multi-label issues; hand-check about 50 sampled pairs; pair counts above are screening estimates.
