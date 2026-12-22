# Blind hand-check of class labels (task A, NLBSE'23 sample)

One reviewer, 200 issues (50 per class) drawn from the sampled train and validation rows. The
reviewer chose a class without seeing the label in the data. Definitions used: bug = something
that should work does not; feature = a request for new or changed behaviour; question = asking how
to do or understand something; documentation = about the documentation itself; unclear = could be
two classes or too short. Answers (keys only, no text): `task_a_v1_labels.jsonl`.

| label in data | bug | feature | question | documentation | unclear | agreement | 95% interval |
|---|---|---|---|---|---|---|---|
| bug | 44 | 2 | 1 | 1 | 2 | 92% | 80-97% |
| feature | 2 | 42 | 2 | 0 | 4 | 91% | 80-97% |
| question | 11 | 5 | 24 | 1 | 9 | 59% | 43-72% |
| documentation | 3 | 8 | 4 | 28 | 7 | 65% | 50-78% |
| all | | | | | 22 | 78% | 71-83% |

Agreement = same class among answers that were not "unclear". Rule fixed beforehand: a class under
80% is reported with a caveat and nothing is relabelled. Question and documentation are under 80%.
Limits: one reviewer; the bug definition used here may pull failing support requests away from
"question"; 41-43 answers per class give intervals of about 14 points either side.

## Collected issues (fresh set), 20 per class

Same blind procedure, 80 issues drawn at random from the fresh set (created 2023 or later).
Answers: `task_a_v1_collected_labels.jsonl`.

| label in data | matches reviewer | agreement | 95% interval |
|---|---|---|---|
| bug | 17 of 20 | 85% | 64-95% |
| feature | 15 of 19 | 79% | 57-91% |
| question | 6 of 20 | 30% | 15-52% |
| documentation | 17 of 18 | 94% | 74-99% |
| all | | 71% | 61-80% (3 unclear) |

Question issues read as bugs in 14 of 20 cases. Documentation labels are much cleaner here than in
the NLBSE'23 sample (94% vs 65%), so differences in documentation F1 between test sets mix label
quality with generalization. Decided before any model result: report per-class F1 always, report
macro-F1 over bug, feature and documentation as a secondary row, and treat cross-set differences
as descriptive.
