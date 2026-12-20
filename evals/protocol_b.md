# Task B protocol: duplicate retrieval (pairs_v1)

The rules below were stated in chat before the runs and committed after the validation results,
so the commit records them but does not prove the order.

## Task
Given a new issue, rank earlier issues of the same repo. Relevant issues are the earlier members
of its duplicate cluster. Queries: 395 validation, 1,321 test (3 excluded, no earlier member by
issue number). Candidates: collected issues with a lower number than the query (4,179-10,740 per
repo). The pool is a sample of each tracker, so absolute scores are optimistic. Text: title plus
the first 2,000 characters of the body; the embedding model truncates to 256 tokens.

## Methods (nothing tuned)
recency (newest first); TF-IDF cosine (sublinear tf, smoothed idf); BM25 (k1 1.5, b 0.75, equal to
rank_bm25 on a toy corpus); MiniLM zero-shot (all-MiniLM-L6-v2, cosine); one hybrid: reciprocal
rank fusion of BM25 and MiniLM (constant 60, equal weights). Document frequencies come from issues
created before 2024-07-01; the vocabulary covers all issues.

## Metrics
Hit@5 (headline), MRR, Recall@5, Precision@5. Intervals: 95% percentile bootstrap resampling whole
clusters; "macro" resamples clusters inside each repo and averages the repo means. Method
comparisons are paired on the same queries.

## Rules fixed before the runs
1. Designated lexical baseline: higher macro MRR on validation (TF-IDF 0.550 vs BM25 0.542, a tie).
2. The dense model stays as a baseline if its macro MRR beats TF-IDF.
3. One hybrid only.
4. Best baseline: highest macro MRR on validation; if the top two are within their paired
   interval, the simpler one.
5. A fine-tuned model counts as a win only if its MRR beats the best baseline on test with a paired
   95% interval that excludes zero, pooled and macro. Otherwise ship the baseline and publish the
   negative result.
6. The test split is run once, in Week 5, with all methods together.

## Validation results (macro over 9 repos)
| method | Hit@5 | MRR |
|---|---|---|
| recency | 0.240 | 0.171 |
| TF-IDF | 0.647 | 0.550 |
| BM25 | 0.646 | 0.542 |
| MiniLM zero-shot | 0.651 | 0.556 |
| hybrid (BM25 + MiniLM) | 0.707 | 0.591 |

Paired macro MRR: MiniLM minus TF-IDF +0.006 [-0.058, +0.074]; hybrid minus MiniLM +0.035
[-0.009, +0.077]; hybrid minus BM25 +0.049 [+0.006, +0.088].

## Decisions after the results
- Rule 4: the top two (hybrid, MiniLM) are within their paired interval on macro MRR, so the
  simpler one, zero-shot MiniLM, is the designated baseline.
- Added afterwards, and only able to raise the bar: the fine-tuned model is also compared with the
  hybrid, and "beats the best baseline" is claimed only if it beats both.

## Limits
Five or six paired comparisons were inspected without correction, so intervals are descriptive.
Per-repo results for kubernetes (12 queries), numpy (11) and pandas (16) are too small to rank.
The first embedding run did not record the model revision. The hand-check found 86% precision for
a sample of the frozen test pairs (see evals/audits/pairs_v1.md), so about one pair in eight is
related rather than an exact duplicate. No text cleaning was applied: boilerplate share did not
differ between hits and misses.
