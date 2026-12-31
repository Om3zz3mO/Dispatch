import threading
from datetime import UTC, datetime, timedelta

from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from dispatch.models import AuditLog, Delivery, Job
from dispatch.queue import enqueue
from dispatch.worker import Handler, run_forever, run_once

T0 = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)


def add(session: Session, name: str = "d1", kind: str = "triage", attempts: int = 5) -> int:
    job_id = enqueue(
        session,
        delivery_id=name,
        event="issues",
        payload={"n": name},
        kind=kind,
        max_attempts=attempts,
        now=T0,
    )
    assert job_id is not None
    return job_id


def record(session: Session, job: Job, delivery: Delivery) -> None:
    session.add(AuditLog(actor="test", action="seen", target=delivery.delivery_id, request={}))


def explode(session: Session, job: Job, delivery: Delivery) -> None:
    record(session, job, delivery)
    session.flush()
    raise RuntimeError("boom")


def rows(session: Session) -> int:
    return session.execute(select(func.count()).select_from(AuditLog)).scalar_one()


def status(engine: Engine, job_id: int) -> tuple[str, str | None]:
    with Session(engine) as fresh:
        job = fresh.get(Job, job_id)
        assert job is not None
        return job.status, job.last_error


def test_empty_queue(session: Session) -> None:
    assert run_once(session, {"triage": record}, now=T0) is None


def test_success_commits_the_handler_writes(session: Session, engine: Engine) -> None:
    job_id = add(session)
    assert run_once(session, {"triage": record}, now=T0) == "done"
    assert status(engine, job_id) == ("done", None)
    with Session(engine) as fresh:
        assert rows(fresh) == 1


def test_failure_drops_the_writes_and_retries(session: Session, engine: Engine) -> None:
    job_id = add(session)
    assert run_once(session, {"triage": explode}, now=T0) == "queued"
    assert status(engine, job_id) == ("queued", "RuntimeError: boom")
    with Session(engine) as fresh:
        assert rows(fresh) == 0
    assert run_once(session, {"triage": record}, now=T0) is None  # backoff: not due yet
    assert run_once(session, {"triage": record}, now=T0 + timedelta(seconds=31)) == "done"


def test_last_attempt_is_dead_lettered(session: Session, engine: Engine) -> None:
    job_id = add(session, attempts=1)
    assert run_once(session, {"triage": explode}, now=T0) == "dead"
    assert status(engine, job_id)[0] == "dead"


def test_unknown_kind_is_a_failure(session: Session, engine: Engine) -> None:
    job_id = add(session, kind="mystery")
    assert run_once(session, {"triage": record}, now=T0) == "queued"
    error = status(engine, job_id)[1]
    assert error is not None and "no handler" in error


def test_job_taken_back_while_running_drops_the_writes(session: Session, engine: Engine) -> None:
    job_id = add(session)

    def slow(s: Session, job: Job, delivery: Delivery) -> None:
        with Session(engine) as other:  # a reclaim by another process
            taken = other.get(Job, job.id)
            assert taken is not None
            taken.status = "queued"
            other.commit()
        record(s, job, delivery)

    assert run_once(session, {"triage": slow}, now=T0) == "lost"
    assert status(engine, job_id)[0] == "queued"
    with Session(engine) as fresh:
        assert rows(fresh) == 0


def test_job_claimed_again_by_another_worker_is_not_completed(
    session: Session, engine: Engine
) -> None:
    job_id = add(session)

    def slow(s: Session, job: Job, delivery: Delivery) -> None:
        with Session(engine) as other:  # reclaimed, then claimed again: a second attempt
            taken = other.get(Job, job.id)
            assert taken is not None
            taken.attempts += 1
            other.commit()
        record(s, job, delivery)

    assert run_once(session, {"triage": slow}, now=T0) == "lost"
    assert status(engine, job_id)[0] == "running"  # still the second worker's job
    with Session(engine) as fresh:
        assert rows(fresh) == 0


def test_run_forever_processes_and_stops(session: Session, engine: Engine) -> None:
    ids = [add(session, "a"), add(session, "b")]
    stop = threading.Event()
    seen: list[int] = []

    def handler(s: Session, job: Job, delivery: Delivery) -> None:
        seen.append(job.id)
        if len(seen) == 2:
            stop.set()

    handlers: dict[str, Handler] = {"triage": handler}
    worker = threading.Thread(
        target=run_forever,
        args=(lambda: Session(engine, expire_on_commit=False), handlers),
        kwargs={"stop": stop, "idle_seconds": 0.05},
    )
    worker.start()
    worker.join(timeout=10)
    assert not worker.is_alive()
    assert seen == ids
    assert [status(engine, i)[0] for i in ids] == ["done", "done"]
