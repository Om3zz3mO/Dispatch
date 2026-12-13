# nlbse24

- Source: https://github.com/nlbse2024/issue-report-classification
- Licence: none stated (no LICENSE file, checked 2026-12-13). Private, evaluation only: never redistributed, never used for training.
- Used for: A, cross-repo test (Tier 1)
- Content: 3,000 issues from 5 repos (bitcoin, react, tensorflow, vscode, opencv), 3 classes (bug, feature, question), balanced, 1,500 train and 1,500 test. Columns: repo, created_at, label, title, body.
- Metric: the competition ranks by the mean of the five per-repo F1 scores. We report the five per-repo scores and their mean, plus macro-F1 and per-class F1. No documentation class here.
- Stored in git: nothing from this dataset except file hashes in the registry.
- Overlap with NLBSE'23 (exact title+body): 153 of 1,500 test rows (bitcoin 65, react 41, tensorflow 40, opencv 7, vscode 0). Remove them from our training data, and report the full test set and the test set without them.
- vscode is also one of our training repos, so it is reported separately from the cross-repo mean. Overlap with our own vscode collection is to check in Week 2.
- Citations: Kallis et al., The NLBSE'24 Tool Competition (2024); Colavito et al., Few-Shot Learning for Issue Report Classification (2023).
