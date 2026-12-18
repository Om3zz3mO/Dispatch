# Hand-check of duplicate pairs (pairs_v1)

One reviewer. y = same underlying problem, n = different, r = related but separate, u = unsure.
Strict precision = y / (y + n + r). Verdicts (ids only) are in `pairs_v1_audit.jsonl`.

## First sample (120 pairs, 40 per kind, spread over repos, before the freeze)

| kind | y | n | r | u | precision |
|---|---|---|---|---|---|
| native | 27 | 0 | 12 | 1 | 69% |
| label+comment | 34 | 0 | 4 | 2 | 89% |
| comment_only | 32 | 1 | 7 | 0 | 80% |
| all | 93 | 1 | 23 | 3 | 79% (71-86%) |

By cluster size the share of "related" rose from 13% (2 members) to 62% (20+ members, 8 judged pairs), so clusters of 20+ are excluded from v1.

## Frozen test sample (60 pairs, drawn from splits/pairs_v1/test.jsonl)

Rule written before reviewing: redo the test set if pooled precision < 75%, or native pairs from airflow/HA/pytorch < 60%.

| group | y | n | r | u | precision |
|---|---|---|---|---|---|
| native, airflow/HA/pytorch | 21 | 0 | 2 | 1 | 91% (of 23) |
| native, other repos | 14 | 0 | 2 | 0 | 88% (of 16) |
| label+comment | 8 | 1 | 1 | 0 | 80% (of 10) |
| comment_only | 8 | 0 | 2 | 0 | 80% (of 10) |
| all | 51 | 1 | 7 | 1 | 86% (75-93%) |

Outcome: both conditions met, pairs_v1 stands. Caveats: small groups, one reviewer, precision only (unlabelled duplicates count as misses in recall), and the first sample found lower precision for native pairs from airflow/HA/pytorch (5 y / 9 r of 14) than this one.
