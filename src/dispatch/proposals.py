"""Proposed writes and the decisions on them: pending, then approved or rejected.

Every decision names the version the person saw. If the proposal was edited since, or already
decided, the decision is refused, so an old Slack message cannot approve something else.
"""

from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from dispatch.models import AuditLog, Proposal

ALLOWED_LABELS = frozenset(
    {"bug", "enhancement", "question", "documentation", "duplicate", "needs-triage"}
)


class StaleProposalError(Exception):
    """The proposal is not pending any more, or it changed after the person saw it."""


def check_labels(labels: Sequence[str]) -> list[str]:
    """Sorted, unique, known labels. A model or a person cannot invent new ones."""
    unknown = sorted(set(labels) - ALLOWED_LABELS)
    if unknown or not labels:
        raise ValueError(f"labels must be a non-empty subset of the allowed set, got {unknown}")
    return sorted(set(labels))


def propose_labels(
    session: Session, *, job_id: int, repo: str, issue_number: int, labels: Sequence[str]
) -> int:
    """Add a proposal without committing. Running the same job again returns the same one."""
    stmt = (
        insert(Proposal)
        .values(
            job_id=job_id,
            repo=repo,
            issue_number=issue_number,
            action="add_labels",
            params={"labels": check_labels(labels)},
        )
        .on_conflict_do_nothing(index_elements=[Proposal.job_id])
        .returning(Proposal.id)
    )
    new_id = session.execute(stmt).scalar_one_or_none()
    if new_id is not None:
        return new_id
    return session.execute(select(Proposal.id).where(Proposal.job_id == job_id)).scalar_one()


def _pending(session: Session, proposal_id: int, version: int) -> Proposal:
    proposal = session.get(Proposal, proposal_id, with_for_update=True, populate_existing=True)
    if proposal is None or proposal.status != "pending" or proposal.version != version:
        session.rollback()
        raise StaleProposalError(f"proposal {proposal_id} was changed or already decided")
    return proposal


def _audit(session: Session, proposal: Proposal, actor: str, action: str) -> None:
    request: dict[str, Any] = {
        "proposal_id": proposal.id,
        "version": proposal.version,
        "params": proposal.params,
    }
    target = f"{proposal.repo}#{proposal.issue_number}"
    session.add(AuditLog(actor=actor, action=action, target=target, request=request))


def decide(
    session: Session, proposal_id: int, *, approve: bool, actor: str, version: int
) -> Proposal:
    proposal = _pending(session, proposal_id, version)
    proposal.status = "approved" if approve else "rejected"
    proposal.decided_by = actor
    proposal.decided_at = datetime.now(UTC)
    _audit(session, proposal, actor, "proposal.approve" if approve else "proposal.reject")
    session.commit()
    return proposal


def edit_labels(
    session: Session, proposal_id: int, labels: Sequence[str], *, actor: str, version: int
) -> Proposal:
    checked = check_labels(labels)
    proposal = _pending(session, proposal_id, version)
    proposal.params = {"labels": checked}
    proposal.version = version + 1
    _audit(session, proposal, actor, "proposal.edit")
    session.commit()
    return proposal
