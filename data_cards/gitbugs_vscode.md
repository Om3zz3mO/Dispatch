# gitbugs_vscode

- Source: https://github.com/av9ash/gitbugs, folder ms_vscode_bugs. Pinned commit in the registry.
- Licence: CC BY 4.0 (README, checked 2026-12-13). Attribution required: Patil, GitBugs, arXiv:2504.09651 (2025).
- Used for: B, secondary external test (Tier 1). Not the main training source.
- Files: vscode_bugs.csv (32,829 reports; columns Issue id, Summary, Created, Resolved, Description, Resolution; 2015-11-13 to 2024-07-25) and vscode_bugs-combined.csv (9,238 rows with a Duplicates list).
- No predefined train/test split for VS Code. We build a time split, keeping clusters together.
- Findings (2026-12-13): 8,640 unique undirected pairs in 3,365 components (largest 230; cap pairs per cluster). Only 371 pairs (341 components) have text on both ends. About 9,400 pair ids have no text in the report file. A sample of 15 of them: 14 closed issues and 1 PR; the 5 highest ids (969065 to 994185) are not found. 159 ids exceed the newest report id and are dropped; 27 entries dropped in all (leading zeros, self-pairs).
- Direction of master and duplicate is not reliable (267 later, 338 earlier): treat clusters as undirected.
- Plan: fetch the missing texts by issue number in Week 2 (drop PRs and not-found ids) and hand-check about 20 recovered pairs. Dedupe against our own vscode collection by issue number.
- Stored in git: IDs, splits, metrics only.
