import pytest
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from dispatch.models import AuditLog, Proposal
from dispatch.proposals import StaleProposalError, decide, edit_labels, propose_labels
from dispatch.queue import enqueue


def make(session: Session, name: str = "d1") -> int:
    job_id = enqueue(session, delivery_id=name, event="issues", payload={}, kind="triage")
    assert job_id is not None
    pid = propose_labels(session, job_id=job_id, repo="o/r", issue_number=7, labels=["bug"])
    session.commit()
    return pid


def actions(session: Session) -> list[str]:
    return list(session.execute(select(AuditLog.action).order_by(AuditLog.id)).scalars())


def test_same_job_gives_one_proposal(session: Session) -> None:
    job_id = enqueue(session, delivery_id="d", event="issues", payload={}, kind="triage")
    assert job_id is not None
    first = propose_labels(session, job_id=job_id, repo="o/r", issue_number=1, labels=["bug"])
    again = propose_labels(session, job_id=job_id, repo="o/r", issue_number=1, labels=["question"])
    session.commit()
    assert first == again
    assert session.execute(select(Proposal.params)).scalar_one() == {"labels": ["bug"]}


def test_unknown_or_empty_labels_are_refused(session: Session) -> None:
    for labels in (["wontfix"], ["bug", "security"], []):
        with pytest.raises(ValueError):
            propose_labels(session, job_id=1, repo="o/r", issue_number=1, labels=labels)
    pid = make(session)
    with pytest.raises(ValueError):
        edit_labels(session, pid, ["nope"], actor="u", version=1)


def test_approve_once_and_audit_it(session: Session) -> None:
    pid = make(session)
    done = decide(session, pid, approve=True, actor="U1", version=1)
    assert (done.status, done.decided_by) == ("approved", "U1")
    with pytest.raises(StaleProposalError):
        decide(session, pid, approve=False, actor="U2", version=1)
    assert actions(session) == ["proposal.approve"]


def test_an_edit_makes_the_old_message_stale(session: Session) -> None:
    pid = make(session)
    edited = edit_labels(session, pid, ["question", "bug", "bug"], actor="U1", version=1)
    assert (edited.version, edited.params) == (2, {"labels": ["bug", "question"]})
    with pytest.raises(StaleProposalError):
        decide(session, pid, approve=True, actor="U2", version=1)
    assert decide(session, pid, approve=False, actor="U2", version=2).status == "rejected"
    assert actions(session) == ["proposal.edit", "proposal.reject"]


def test_a_decision_made_elsewhere_is_seen(session: Session, engine: Engine) -> None:
    pid = make(session)
    session.get(Proposal, pid)  # loaded while still pending
    session.commit()
    with Session(engine, expire_on_commit=False) as other:
        decide(other, pid, approve=True, actor="U1", version=1)
    with pytest.raises(StaleProposalError):
        decide(session, pid, approve=False, actor="U2", version=1)
