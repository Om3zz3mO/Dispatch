# repo_kubernetes_kubernetes

- Source: https://github.com/kubernetes/kubernetes
- Licence: Apache-2.0 (checked 2026-12-13). This covers the project's code, not the issue text.
- Used for: A(test only),D
- Tier: 1 (see data/registry.yaml)
- Stored in git: issue IDs, splits, metrics only
- Private (gitignored): raw issue text
- Class labels: bug=`kind/bug`; feature=`kind/feature`; question=`kind/support`; docs=`kind/documentation`
- Duplicate signal: label `triage/duplicate` exists (51 closed) but only 8 had a usable original, so excluded from task B.
- Survey counts (2026-12-13): closed: bug 15,226; feature 5,888; question 2,910; docs 1,084
- Label mapping: scripts/data/label_map.json (`enhancement`-style labels map to the `feature` class)
- Known issues: Held out entirely from training as the cross-repo test set for task A. Ignore `sig/docs`, `area/docker`, `kind/deprecation`.
- Planned checks (Week 2): drop multi-label issues; hand-check about 50 sampled pairs; pair counts above are screening estimates.
