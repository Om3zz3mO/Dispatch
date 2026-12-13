# Architecture decisions

Each decision: what we chose, why, what we gave up.

## 1. The gateway verifies and enqueues, and does nothing else
GitHub expects a quick response to a webhook, so the handler only checks the signature, stores the event and returns. All real work (triage, LLM calls, Slack) runs later in workers.
- Signature: HMAC-SHA256 over the raw request body, compared in constant time against `X-Hub-Signature-256`.
- Duplicates: `X-GitHub-Delivery` is stored with a unique constraint, so a redelivery is acknowledged and ignored.
- Cost: an event is not processed until a worker picks it up.

## 2. The queue is a Postgres table using `FOR UPDATE SKIP LOCKED`
One database holds events, jobs and the audit log, so enqueueing and deduplication happen in one transaction. Retries use backoff and a dead-letter state after N attempts.
- Alternative: Redis or Celery. It adds a service to run and a second place that must stay consistent with the database.
- Cost: lower throughput than a dedicated broker, which is fine for one repo's issue traffic.

## 3. A human approves every write
The agent drafts an action. A person approves, rejects or edits it in Slack. Only then does the GitHub App write, with least-privilege permissions, and every write goes in an audit log. During development it runs only on the sandbox repo.
- Cost: slower than full automation, and that is the point.

## 4. One LLM adapter with recorded responses
All model calls go through a single interface, so providers can change when free limits change. Every eval run records its responses (cassettes), and tests run with the network disabled.
- Cost: recorded responses must be refreshed when prompts change.

## 5. Evaluation is protected from our own tuning
Splits are frozen and hashed before training. Each test set is run once, with intervals. The backtest replays events in time order using only what was known at that moment. CI cases are labelled real or synthetic.

## 6. Models are trained offline, and the repo holds no raw text
Training happens in Kaggle notebooks that import this package. The repo keeps code, ID lists, splits and metrics. Raw issue text and model weights stay private.