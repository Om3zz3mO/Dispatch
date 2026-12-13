# repo_microsoft_vscode

- Source: https://github.com/microsoft/vscode
- Licence: MIT (checked 2026-12-13). This covers the project's code, not the issue text.
- Used for: A,B,D
- Tier: 1 (see data/registry.yaml)
- Stored in git: issue IDs, splits, metrics only
- Private (gitignored): raw issue text
- Class labels: bug=`bug`; feature=`feature-request`; question=`*question`; docs=none
- Duplicate signal: label `*duplicate` (plus comment and native events). Exclude the `~chat-*` labels (many-to-one links to meta issues).
- Survey counts (2026-12-13): closed: bug 42,225; feature 25,412; question 6,749; docs 0; dup 30,282 (sample estimate: ~86% have a usable original)
- Label mapping: scripts/data/label_map.json (`enhancement`-style labels map to the `feature` class)
- Known issues: Overlaps GitBugs (VS Code): dedupe before splitting and keep GitBugs items out of the fresh test. Cap its sample so it does not dominate. `debug` is a component label, not a bug label. No docs class.
- Planned checks (Week 2): drop multi-label issues; hand-check about 50 sampled pairs; pair counts above are screening estimates.
