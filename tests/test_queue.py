import threading
from datetime import UTC, datetime, timedelta

from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from dispatch.models import Delivery, Job
from dispatch.queue import claim_next, complete, enqueue, fail, reclaim_stuck

T0 = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)


def add(session: Session, name: str, **kw: object) -> int:
    job_id = enqueue(
        session,
        delivery_id=name,
        event="issues",
        payload={"n": name},
        kind="triage",
        **kw,  # type: ignore[arg-type]
    )
    assert job_id is not None
    return job_id


def count(session: Session, model: type[Delivery] | type[Job]) -> int:
    return session.execute(select(func.count()).select_from(model)).scalar_one()


def test_duplicate_delivery_is_ignored(session: Session) -> None:
    assert enqueue(session, delivery_id="d1", event="issues", payload={}, kind="triage")
    assert enqueue(session, delivery_id="d1", event="issues", payload={}, kind="triage") is None
    assert count(session, Delivery) == 1
    assert count(session, Job) == 1


def test_claim_order_and_state(session: Session) -> None:
    first = add(session, "a", now=T0)
    second = add(session, "b", now=T0 + timedelta(seconds=1))
    job = claim_next(session, now=T0 + timedelta(minutes=1))
    assert job is not None and job.id == first
    assert (job.status, job.attempts) == ("running", 1)
    nxt = claim_next(session, now=T0 + timedelta(minutes=1))
    assert nxt is not None and nxt.id == second
    assert claim_next(session, now=T0 + timedelta(minutes=1)) is None


def test_job_not_due_is_not_claimed(session: Session) -> None:
    add(session, "a", now=T0 + timedelta(hours=1))
    assert claim_next(session, now=T0) is None
    assert claim_next(session, now=T0 + timedelta(hours=1, seconds=1)) is not None


def test_complete(session: Session) -> None:
    job_id = add(session, "a", now=T0)
    assert claim_next(session, now=T0) is not None
    assert complete(session, job_id, now=T0)
    assert not complete(session, job_id, now=T0)  # no longer running
    assert claim_next(session, now=T0 + timedelta(days=1)) is None


def test_retry_with_backoff_then_dead_letter(session: Session) -> None:
    job_id = add(session, "a", max_attempts=2, now=T0)
    assert claim_next(session, now=T0) is not None
    assert fail(session, job_id, "boom", now=T0) == "queued"
    assert claim_next(session, now=T0 + timedelta(seconds=29)) is None  # backoff is 30 s
    again = claim_next(session, now=T0 + timedelta(seconds=31))
    assert again is not None and again.attempts == 2
    assert fail(session, job_id, "boom again", now=T0 + timedelta(seconds=31)) == "dead"
    assert claim_next(session, now=T0 + timedelta(days=1)) is None
    dead = session.get(Job, job_id)
    assert dead is not None and dead.status == "dead" and dead.last_error == "boom again"


def test_stuck_job_is_reclaimed(session: Session) -> None:
    job_id = add(session, "a", now=T0)
    assert claim_next(session, now=T0) is not None
    assert reclaim_stuck(session, now=T0 + timedelta(minutes=5)) == 0
    assert reclaim_stuck(session, now=T0 + timedelta(minutes=11)) == 1
    job = session.get(Job, job_id)
    assert job is not None and job.status == "queued" and job.last_error == "worker timeout"


def test_locked_job_is_skipped_not_waited_on(engine: Engine) -> None:
    with Session(engine, expire_on_commit=False) as a, Session(engine, expire_on_commit=False) as b:
        first = add(a, "a", now=T0)
        second = add(a, "b", now=T0 + timedelta(seconds=1))
        # worker A holds a row lock on the first job without finishing its transaction
        held = a.execute(
            select(Job).order_by(Job.run_after, Job.id).limit(1).with_for_update()
        ).scalar_one()
        assert held.id == first
        got = claim_next(b, now=T0 + timedelta(minutes=1))
        assert got is not None and got.id == second  # skipped the locked row, did not block
        a.rollback()


def test_many_workers_never_share_a_job(engine: Engine) -> None:
    with Session(engine, expire_on_commit=False) as s:
        for i in range(40):
            add(s, f"d{i}")
    claimed: list[int] = []
    guard = threading.Lock()

    def worker() -> None:
        with Session(engine, expire_on_commit=False) as s:
            while (job := claim_next(s)) is not None:
                with guard:
                    claimed.append(job.id)

    threads = [threading.Thread(target=worker) for _ in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(claimed) == 40
    assert len(set(claimed)) == 40
