# Repo summary (survey of 2026-12-13)

Numbers come from my survey outputs. Exact label unions use the search API. Pair counts are screening estimates (rough regex), to be hand-checked in Week 2. Counts shift as issues change.

## 1. Role, licence and size

| Repo | Licence | A | B | D | Open | Closed | New in 12 months |
|---|---|---|---|---|---|---|---|
| microsoft/vscode | MIT | yes (3 classes) | yes, capped | yes | 18,651 | 242,544 | 40,841 |
| pandas-dev/pandas | BSD-3-Clause | yes | yes | yes | 1,414 | 27,383 | 850 |
| nodejs/node | MIT (GitHub: NOASSERTION) | yes | yes | yes | 650 | 20,722 | 1,545 |
| denoland/deno | MIT | yes | yes | yes | 1,398 | 13,889 | 1,622 |
| apache/airflow | Apache-2.0 | yes (3 classes) | yes | yes | 1,131 | 14,669 | 2,485 |
| numpy/numpy | BSD-3-Clause (GitHub: NOASSERTION) | yes | yes | yes | 1,877 | 12,392 | 576 |
| scikit-learn/scikit-learn | BSD-3-Clause | yes | no | yes | 1,533 | 10,907 | 594 |
| kubernetes/kubernetes | Apache-2.0 | test only (held out) | no | yes | 1,943 | 48,236 | 1,958 |
| home-assistant/core | Apache-2.0 | no | yes | yes | 2,866 | 74,803 | 11,808 |
| pytorch/pytorch | BSD-3-Clause (GitHub: NOASSERTION) | no | yes (native only) | yes | 14,986 | 48,930 | 8,099 |
| tensorflow/tensorflow | Apache-2.0 | excluded | excluded | excluded | 419 | 41,622 | 1,019 |
| django/django | BSD-3-Clause | excluded | excluded | excluded | issues disabled | n/a | n/a |

D is provisional until the owner and priority check is done (section 7).

## 2. Class labels (task A mapping)

| Repo | bug | feature | question | docs |
|---|---|---|---|---|
| vscode | `bug` | `feature-request` | `*question` | none |
| pandas | `Bug` | `Enhancement` | `Usage Question` | `Docs` |
| node | `confirmed-bug` + `regression` | `feature request` | `question` | `doc` |
| deno | `bug` | `feat` | `question` | `docs` |
| airflow | `kind:bug` | `kind:feature` | none (Discussions) | `kind:documentation` |
| numpy | `00 - Bug` | `01 - Enhancement` | `33 - Question` | `04 - Documentation` |
| scikit-learn | `Bug` | `New Feature` + `Enhancement` | `Question` | `Documentation` |
| kubernetes | `kind/bug` | `kind/feature` | `kind/support` | `kind/documentation` |
| home-assistant | `bug` (not used for A) | `feature-request` + `enhancement` + `new-feature` | `question` | `documentation` + `docs-missing` |
| pytorch | none | `feature` + `enhancement` | none | `module: docs` |

## 3. Closed-issue class counts

| Repo | bug | feature | question | docs | Task A classes |
|---|---|---|---|---|---|
| vscode | 42,225 | 25,412 | 6,749 | 0 | 3 |
| pandas | 8,864 | 3,337 | 1,714 | 2,601 | 4 |
| node | 1,040 + 49 from `regression` (about 1,090, approximate) | 2,111 | 1,682 | 1,385 | 4 |
| deno | 3,557 | 520 | 200 | 86 | 4 (docs small) |
| airflow | 8,613 | 3,142 | 0 | 591 | 3 |
| numpy | 4,620 | 694 | 391 | 965 | 4 |
| scikit-learn | 2,188 | 1,334 | 119 | 1,424 | 4 (question small) |
| kubernetes | 15,226 | 5,888 | 2,910 | 1,084 | 4 (test only) |
| home-assistant | 218 | 650 | 265 | 18 | sparse, not used |
| pytorch | 0 | 1,632 | 0 | 1,504 | not used |

## 4. Duplicates (task B)

| Repo | Signal | Total labelled | Pairs found | Basis |
|---|---|---|---|---|
| vscode | `*duplicate` label, comments, native events | 30,282 | 259 of latest 300 (86%) | estimate; overlaps GitBugs |
| pandas | `Duplicate Report` | 1,136 | 194 of latest 300 (65%) | estimate; ~734 |
| node | `duplicate` | 559 | 248 of latest 300 (83%) | estimate; ~462 |
| deno | `duplicate` | 230 | 180 (all sampled) | regex-matched |
| airflow | `duplicate` | 225 | 119 (all sampled) | regex-matched |
| numpy | `50 - Duplicate` | 135 | 64 (all sampled) | regex-matched |
| home-assistant | `duplicate` only | 162 | 95 (all sampled) | regex-matched |
| pytorch | native `duplicateOf`, no label | n/a | 116 native + 26 comment in latest 300 | native reliable; extrapolation is not |
| kubernetes | `triage/duplicate` | 51 | 8 | too few, excluded from B |
| scikit-learn | none | 0 | 5 of 300 (2 native) | excluded from B |

## 5. Exclusions and traps

| Repo | Ignore | Reason |
|---|---|---|
| vscode | `~chat-*`, `debug`, `debug-*` | many-to-one links to meta issues; component labels |
| pandas | `duplicated` | likely about the DataFrame method (not yet confirmed) |
| node | `debugger` | component label |
| deno | `v8`, `compile`, `patch`, `--watch`, `custom runtime`, `debugger` | topics, not types |
| airflow | `provider:docker`, `Stale Bug Report`, `AIP-81` | topic and process labels |
| kubernetes | `sig/docs`, `area/docker`, `kind/deprecation` | not issue types |
| home-assistant | `potential-duplicate`, `integration: *`, `docker` | bot guess; component family; `docker` is a topic label (5 issues checked) |
| pytorch | `topic: *`, `module: dependency bug`, `PT2-Bug-Bash`, `dynamo-must-fix` | sub-area or PR labels |
| tensorflow | whole repo | messy labels, no duplicate signal |
| django | whole repo | issues disabled (uses Trac) |

## 6. Special notes

- **vscode:** overlaps GitBugs, so dedupe before splitting. Cap its sample. No docs class.
- **node:** `confirmed-bug` is applied after triage, so the bug class is a biased subset. 8 of the 49 extra `regression` issues were checked and all read as bugs.
- **airflow:** `priority:critical` is a real priority label. Keep it as a signal for D, not a class.
- **kubernetes:** held out entirely from training as the cross-repo test for A.
- **home-assistant:** type labels look sparse (survey observation, not independently verified).
- **pytorch:** native duplicates are probably rarer in older years; check the year spread before the time split.
- **node, numpy, pytorch:** GitHub shows NOASSERTION; the licences are the ones verified by hand.

## 7. Not measured yet

- **Task D (checked 2026-12-13).** Owner is scored against later assignees (owner match rate, about 200 issues); every repo has enough assigned closed issues, but "assigned" is not "owner at triage", so hand-check about 20 per repo. Priority is scored only where real level labels exist (airflow, kubernetes, numpy, scikit-learn); elsewhere it is a heuristic shown with its reason.

| Repo | Assigned closed | CODEOWNERS | Priority labels | Owner D | Priority scoreable |
|---|---|---|---|---|---|
| vscode | 192,479 | .github/CODEOWNERS | `important` (check) | strong | no |
| home-assistant | 28,831 | CODEOWNERS | none | strong | no |
| kubernetes | 20,257 | OWNERS (root, different format) | `priority/*`, `needs-priority` | strong | yes |
| pytorch | 13,107 | none found (4 paths) | `high priority`, `low priority` | strong | partly |
| airflow | 4,327 | .github/CODEOWNERS | `priority:critical/high/medium/low` | good | yes |
| pandas | 2,559 | .github/CODEOWNERS | none | good | no |
| deno | 2,400 | none found (4 paths) | `high priority` | good | partly |
| node | 773 | .github/CODEOWNERS | none | marginal | no |
| scikit-learn | 334 | none found (4 paths) | `High Priority`, `Low Priority` | marginal | yes |
| numpy | 259 | none found (4 paths) | `Priority: high`, `Priority: low` | marginal | yes |
- Year spread of duplicates (for the time split, especially pytorch).
- Multi-label overlap (issues with two class labels are dropped).
- Public datasets: NLBSE'23, NLBSE'24, GitBugs, LogChunks, workflow-failure study, JetBrains/CI-Repair, and the sandbox.
