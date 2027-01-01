"""Turn a new issue into a proposal. Rules only for now; the classifier comes later."""

from sqlalchemy.orm import Session

from dispatch.models import Delivery, Job
from dispatch.proposals import propose_labels


def triage(session: Session, job: Job, delivery: Delivery) -> None:
    """Propose `needs-triage` for a newly opened issue. Other actions are ignored, so that our
    own label writes, which GitHub reports back as events, cannot start a loop."""
    if delivery.event != "issues" or delivery.payload.get("action") != "opened":
        return
    propose_labels(
        session,
        job_id=job.id,
        repo=str(delivery.payload["repository"]["full_name"]),
        issue_number=int(delivery.payload["issue"]["number"]),
        labels=["needs-triage"],
    )
