# repo_denoland_deno

- Source: https://github.com/denoland/deno
- Licence: MIT (checked 2026-12-13). This covers the project's code, not the issue text.
- Used for: A,B,D
- Tier: 1 (see data/registry.yaml)
- Stored in git: issue IDs, splits, metrics only
- Private (gitignored): raw issue text
- Class labels: bug=`bug`; feature=`feat`; question=`question`; docs=`docs`
- Duplicate signal: label `duplicate` plus comments
- Survey counts (2026-12-13): closed: bug 3,557; feature 520; question 200; docs 86; dup 230 (180 pairs found with a usable original)
- Label mapping: scripts/data/label_map.json (`enhancement`-style labels map to the `feature` class)
- Known issues: Docs class is small.
- Planned checks (Week 2): drop multi-label issues; hand-check about 50 sampled pairs; pair counts above are screening estimates.
