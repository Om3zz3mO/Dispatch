# repo_pytorch_pytorch

- Source: https://github.com/pytorch/pytorch
- Licence: BSD-3-Clause (checked 2026-12-13). GitHub shows NOASSERTION; see notes. This covers the project's code, not the issue text.
- Used for: B,D
- Tier: 1 (see data/registry.yaml)
- Stored in git: issue IDs, splits, metrics only
- Private (gitignored): raw issue text
- Class labels: feature=`feature` + `enhancement`; docs=`module: docs`; bug=none; question=none
- Duplicate signal: no duplicate label. Use GitHub's native 'closed as duplicate' event (`ClosedEvent.duplicateOf`). 116 of the latest 300 closed issues had one; comment matches (26) are unverified.
- Survey counts (2026-12-13): closed: feature 1,632; docs 1,504; total closed about 48,900
- Label mapping: scripts/data/label_map.json (`enhancement`-style labels map to the `feature` class)
- Known issues: No usable bug or question labels, so not used for task A. Native duplicates are probably rarer in older years: check the year spread before the time split. GitHub shows NOASSERTION because of bundled notices; main project licence verified by hand.
- Planned checks (Week 2): drop multi-label issues; hand-check about 50 sampled pairs; pair counts above are screening estimates.
