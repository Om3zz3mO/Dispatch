# nlbse23

- Source: https://github.com/nlbse2023/issue-report-classification (public archive)
- Licence: AGPL-3.0 on the repo (checked 2026-12-13). No separate data licence seen. Do not copy their code into this repo.
- Used for: A (classification), Tier 1
- Content: about 1.4M labelled issues (bug, enhancement, question, documentation), English only, 90/10 train/test split. Fields: label, id, title, body, author association.
- Stored in git: ID lists, splits, metrics only. Raw text stays private.
- Official metric: micro-F1. We report macro-F1 and per-class F1 as well.
- Label mapping: `enhancement` maps to the `feature` class.
- Known issues: check for a repo column; without one we cannot split by repo or measure overlap with our 10 repos.
- Citation: Kallis et al., The NLBSE'23 Tool Competition (2023).

## Checks done 2026-12-13

- Columns: id, labels, title, body, author_association. No repo or date column, so no repo split or time split from this source.
- Row counts match the competition page: train 1,275,881; test 142,320. Class split: bug 52.6%, feature 37.0%, question 6.0%, documentation 4.4%.
- ids are not unique. Train: 29,728 ids repeat (26,662 identical rows, 248 same text with different label, 2,818 different text under the same id). Test: 486 ids repeat (447 identical, 3 conflicting, 36 different text). Use id plus a text hash as the key.
- Empty bodies: 4,686 train, 465 test (about 0.4%).
- Labels block pasted into the body: 248 train, 25 test (0.02%). Strip during cleaning.
- Train/test overlap: 9,610 test rows (6.8%) have the same title and body as a train row. For 9,538 of them a train copy has the same label (72 differ). Exact-hash only, so a lower bound.
- Sample row: a migrated Python issue labelled documentation whose original labels also include type-feature. Expect some label noise.

## Cleaning plan (Week 2)

1. Drop identical repeats and issues whose same text has different labels. Record the counts.
2. Remove train rows whose title and body appear in the test set.
3. Strip pasted labels blocks from bodies.
4. Report two test numbers: the full official test set (comparable with the competition) and the deduped test set (the headline). Report micro-F1, macro-F1 and per-class F1.
