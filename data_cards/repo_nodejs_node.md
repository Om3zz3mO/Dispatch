# repo_nodejs_node

- Source: https://github.com/nodejs/node
- Licence: MIT (checked 2026-12-13). GitHub shows NOASSERTION; see notes. This covers the project's code, not the issue text.
- Used for: A,B,D
- Tier: 1 (see data/registry.yaml)
- Stored in git: issue IDs, splits, metrics only
- Private (gitignored): raw issue text
- Class labels: bug=`confirmed-bug` + `regression`; feature=`feature request`; question=`question`; docs=`doc`
- Duplicate signal: label `duplicate` plus comments
- Survey counts (2026-12-13): closed: bug 1,040; feature 2,111; question 1,682; docs 1,385; dup 559 (about 83% of the latest 300 had a usable original)
- Label mapping: scripts/data/label_map.json (`enhancement`-style labels map to the `feature` class)
- Known issues: Label check done: node's only bug-type labels are `confirmed-bug`, `regression` and `debugger` (a component label). `confirmed-bug` is applied after maintainers confirm, so the bug class is a biased subset and unlabelled bug reports are missing. Decide on adding `regression` after the overlap check. GitHub shows NOASSERTION because the LICENSE file bundles third-party notices; main project licence verified by hand. 8 of 49 extra regression issues checked, all read as bugs.
- Planned checks (Week 2): drop multi-label issues; hand-check about 50 sampled pairs; pair counts above are screening estimates.
