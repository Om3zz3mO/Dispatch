"""Postgres-backed job queue: dedupe on enqueue, SKIP LOCKED claims, retry, dead-letter."""

from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from dispatch.models import Delivery, Job

BACKOFF_BASE_SECONDS = 30
BACKOFF_CAP_SECONDS = 3600
MAX_ERROR_CHARS = 2000


def utcnow() -> datetime:
    return datetime.now(UTC)


def backoff(attempts: int) -> timedelta:
    seconds = min(BACKOFF_BASE_SECONDS * 2 ** max(attempts - 1, 0), BACKOFF_CAP_SECONDS)
    return timedelta(seconds=seconds)


def enqueue(
    session: Session,
    *,
    delivery_id: str,
    event: str,
    payload: dict[str, Any],
    kind: str,
    max_attempts: int = 5,
    now: datetime | None = None,
) -> int | None:
    """Store the delivery and queue a job. Returns the job id, or None for a duplicate."""
    stmt = (
        insert(Delivery)
        .values(delivery_id=delivery_id, event=event, payload=payload)
        .on_conflict_do_nothing(index_elements=[Delivery.delivery_id])
        .returning(Delivery.id)
    )
    delivery_pk = session.execute(stmt).scalar_one_or_none()
    if delivery_pk is None:
        session.rollback()
        return None
    when = now or utcnow()
    job = Job(
        delivery_pk=delivery_pk,
        kind=kind,
        status="queued",
        attempts=0,
        max_attempts=max_attempts,
        run_after=when,
        created_at=when,
        updated_at=when,
    )
    session.add(job)
    session.flush()
    job_id = job.id
    session.commit()
    return job_id


def claim_next(session: Session, *, now: datetime | None = None) -> Job | None:
    """Claim the oldest due job. Concurrent callers never receive the same job."""
    when = now or utcnow()
    stmt = (
        select(Job)
        .where(Job.status == "queued", Job.run_after <= when)
        .order_by(Job.run_after, Job.id)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    job = session.execute(stmt).scalar_one_or_none()
    if job is None:
        session.rollback()
        return None
    job.status = "running"
    job.attempts += 1
    job.locked_at = when
    job.updated_at = when
    session.commit()
    return job


def complete(
    session: Session, job_id: int, *, now: datetime | None = None, attempt: int | None = None
) -> bool:
    when = now or utcnow()
    job = session.get(Job, job_id, with_for_update=True, populate_existing=True)
    if job is None or job.status != "running" or attempt not in (None, job.attempts):
        session.rollback()
        return False
    job.status = "done"
    job.locked_at = None
    job.updated_at = when
    session.commit()
    return True


def fail(
    session: Session,
    job_id: int,
    error: str,
    *,
    now: datetime | None = None,
    attempt: int | None = None,
) -> str | None:
    """Retry with backoff or dead-letter. Returns the new status, or None if not running."""
    when = now or utcnow()
    job = session.get(Job, job_id, with_for_update=True, populate_existing=True)
    if job is None or job.status != "running" or attempt not in (None, job.attempts):
        session.rollback()
        return None
    job.last_error = error[:MAX_ERROR_CHARS]
    job.locked_at = None
    job.updated_at = when
    if job.attempts >= job.max_attempts:
        job.status = "dead"
    else:
        job.status = "queued"
        job.run_after = when + backoff(job.attempts)
    status = job.status
    session.commit()
    return status


def reclaim_stuck(
    session: Session,
    *,
    older_than: timedelta = timedelta(minutes=10),
    now: datetime | None = None,
) -> int:
    """Fail jobs that have been running too long, for example after a worker crash."""
    when = now or utcnow()
    stmt = select(Job.id).where(Job.status == "running", Job.locked_at < when - older_than)
    ids = list(session.execute(stmt).scalars())
    session.rollback()
    return sum(1 for i in ids if fail(session, i, "worker timeout", now=when) is not None)
