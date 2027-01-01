"""Take jobs off the queue and run a handler for each kind.

Delivery is at least once: a job can run again after a crash or a timeout, so handlers must be
idempotent. A handler adds rows to the session and does not commit; its writes are committed
together with the job's "done" status, and discarded if it raises.
"""

import signal
import threading
import time
from collections.abc import Callable, Mapping
from datetime import datetime

import structlog
from sqlalchemy.orm import Session

from dispatch.db import new_session
from dispatch.models import Delivery, Job
from dispatch.queue import claim_next, complete, fail, reclaim_stuck
from dispatch.triage import triage

Handler = Callable[[Session, Job, Delivery], None]

log = structlog.get_logger()


def run_once(
    session: Session, handlers: Mapping[str, Handler], *, now: datetime | None = None
) -> str | None:
    """Run the next due job. Returns "done", "queued" (will retry), "dead", "lost" or None."""
    job = claim_next(session, now=now)
    if job is None:
        return None
    job_id, kind, delivery_pk, attempt = job.id, job.kind, job.delivery_pk, job.attempts
    try:
        handler = handlers.get(kind)
        if handler is None:
            raise LookupError(f"no handler for kind {kind!r}")
        delivery = session.get(Delivery, delivery_pk)
        if delivery is None:
            raise LookupError("delivery row is missing")
        handler(session, job, delivery)
        # "lost" means the job was taken back while we ran; the handler's writes are dropped
        status = "done" if complete(session, job_id, now=now, attempt=attempt) else "lost"
    except Exception as exc:
        session.rollback()
        error = f"{type(exc).__name__}: {exc}"
        status = fail(session, job_id, error, now=now, attempt=attempt) or "lost"
        # the message may quote issue text, so only the type goes to the log
        log.warning("job_failed", job_id=job_id, kind=kind, error=type(exc).__name__, status=status)
        return status
    log.info("job_finished", job_id=job_id, kind=kind, status=status)
    return status


def run_forever(
    session_factory: Callable[[], Session],
    handlers: Mapping[str, Handler],
    *,
    stop: threading.Event,
    idle_seconds: float = 1.0,
    reclaim_every: float = 60.0,
) -> None:
    last_reclaim = float("-inf")
    while not stop.is_set():
        try:
            with session_factory() as session:
                if time.monotonic() - last_reclaim >= reclaim_every:
                    reclaim_stuck(session)
                    last_reclaim = time.monotonic()
                status = run_once(session, handlers)
        except Exception as exc:  # the database is unreachable: wait and try again
            log.error("worker_loop_error", error=type(exc).__name__)
            status = None
        if status is None:
            stop.wait(idle_seconds)


def log_only(session: Session, job: Job, delivery: Delivery) -> None:
    """Placeholder until the triage, comment and CI handlers exist."""
    log.info("received", job_id=job.id, kind=job.kind, event_name=delivery.event)


HANDLERS: dict[str, Handler] = {
    "triage": triage,
    "comment": log_only,
    "ci_investigate": log_only,
}


def main() -> None:
    stop = threading.Event()
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    log.info("worker_started", kinds=sorted(HANDLERS))
    run_forever(new_session, HANDLERS, stop=stop)
    log.info("worker_stopped")


if __name__ == "__main__":
    main()
