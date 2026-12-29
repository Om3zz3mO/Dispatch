# Task A protocol: issue classification (task_a_v1)

The rules below were stated before the baseline runs; this file was committed after them.

## Data
Train 40,000 (10,000 per class) and validation 4,000 (natural mix) from NLBSE'23. Test sets: NLBSE'23
clean (132,346, headline) and official (142,320), NLBSE'24 (1,500), collected issues from 2023 on, and
unseen repos (numpy, airflow). Text: title plus the first 2,000 characters of the body.

## Rules
Headline: macro-F1 over the classes present, with per-class F1 and micro-F1. Secondary row: macro-F1
without question. Raw predictions are the headline; a prior-corrected row is extra. Only C is tuned
(0.3, 1, 3, 10), on validation. Each test set is evaluated once, in Week 5. A fine-tuned model wins only
if it beats the best baseline on the clean NLBSE'23 test and the fresh set with paired 95% intervals
that exclude zero; otherwise the baseline ships and the negative result is reported.

## Validation results
| model | macro-F1 | without question | micro-F1 |
|---|---|---|---|
| TF-IDF + LR | 0.651 | 0.705 | 0.770 |
| MiniLM + LR | 0.574 | 0.649 | 0.717 |

Paired macro-F1, TF-IDF minus MiniLM: +0.076 [+0.058, +0.097]. Best baseline: TF-IDF + LR.
Still to run: the capped zero-shot LLM baseline.
Chosen C: 1.0 for both (grid 0.3-10, interior; macro-F1 varied by at most 0.013).

## Limits
Question and documentation labels are noisy (see evals/audits/task_a_v1.md). NLBSE'23 contains some
issues from several collected repos, so only numpy and airflow are treated as unseen. Differences in
per-class F1 between test sets mix label quality with generalization.
