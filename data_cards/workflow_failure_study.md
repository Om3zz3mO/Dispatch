# workflow_failure_study

- Source: https://github.com/zhengly1/workflow_failure (replication package of "Why Do GitHub Actions Workflows Fail? An Empirical Study")
- Licence: none stated (no LICENSE file in the clone, checked 2026-12-13). Private, evaluation only.
- Used for: C, root-cause category check, Tier 1 (labels only: logs unrecoverable, no evaluation cases).
- Content: replication-labeling.xlsx, 375 labelled failed jobs from 260 projects; columns job_id, url, project_name, job_name, workflow_name, step, root cause, sub-category-tag, sub-category, category, action/script. Categories: Compilation 151, Testing 120, Environment/Configurations 48, Quality 44, GitHub Issues 12.
- Java only (selection query in data/results.json); mostly Maven and Gradle.
- No logs, no culprit commit. Logs must be fetched from the job URLs and may have expired (runs are from 2023). Result of the fetch test: checked 2026-12-13 with a working token (control log download succeeded): 0 of 12 sampled job logs retrievable and 8 of 8 sampled run records not found (HTTP 404), so the 2023 runs appear deleted; labels only.
- If most logs are gone, the study contributes no cases and is recorded as unusable for evaluation.
- Stored in git: job IDs only.
