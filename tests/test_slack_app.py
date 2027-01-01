from typing import Any

from pydantic import SecretStr
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from dispatch.models import AuditLog, Proposal
from dispatch.queue import enqueue
from dispatch.slack_app import (
    SlackSettings,
    build_app,
    on_decision,
    open_edit,
    post_pending,
    submit_edit,
)
from dispatch.triage import triage
from dispatch.worker import run_once

APPROVERS = frozenset({"UOK"})


class FakeSlack:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def __getattr__(self, name: str) -> Any:
        def call(**kwargs: Any) -> dict[str, str]:
            self.calls.append((name, kwargs))
            return {"channel": "C1", "ts": f"{len(self.calls)}.0"}

        return call

    def names(self) -> list[str]:
        return [n for n, _ in self.calls]


def open_issue(session: Session, action: str = "opened", title: str = "Crash") -> None:
    payload = {
        "action": action,
        "issue": {"number": 7, "title": title},
        "repository": {"full_name": "o/sandbox"},
    }
    assert enqueue(session, delivery_id=action, event="issues", payload=payload, kind="triage")
    assert run_once(session, {"triage": triage}) == "done"


def proposal(session: Session) -> Proposal:
    return session.execute(select(Proposal).execution_options(populate_existing=True)).scalar_one()


def click(user: str, value: str) -> dict[str, Any]:
    return {
        "user": {"id": user},
        "channel": {"id": "C1"},
        "trigger_id": "t",
        "actions": [{"value": value}],
    }


def test_only_opened_issues_get_a_proposal(session: Session) -> None:
    open_issue(session, action="labeled")
    assert session.execute(select(func.count()).select_from(Proposal)).scalar_one() == 0
    open_issue(session)
    assert proposal(session).params == {"labels": ["needs-triage"]}


def test_posted_once_with_untrusted_text_escaped(session: Session) -> None:
    open_issue(session, title="<!channel> & <https://evil.example|click>")
    slack = FakeSlack()
    assert post_pending(session, slack, "C1") == 1
    assert post_pending(session, slack, "C1") == 0
    text = slack.calls[0][1]["blocks"][0]["text"]["text"]
    assert "<!channel>" not in text and "<https://evil" not in text
    assert "&lt;!channel&gt;" in text
    assert proposal(session).slack_ts == "1.0"


def test_a_stranger_cannot_decide(session: Session) -> None:
    open_issue(session)
    slack = FakeSlack()
    post_pending(session, slack, "C1")
    value = f"{proposal(session).id}:1"
    on_decision(session, slack, click("UNOPE", value), approve=True, approvers=APPROVERS)
    open_edit(session, slack, click("UNOPE", value), approvers=APPROVERS)
    assert proposal(session).status == "pending"
    assert slack.names() == ["chat_postMessage", "chat_postEphemeral", "chat_postEphemeral"]


def test_approve_updates_the_message_and_removes_buttons(session: Session) -> None:
    open_issue(session)
    slack = FakeSlack()
    post_pending(session, slack, "C1")
    body = click("UOK", f"{proposal(session).id}:1")
    on_decision(session, slack, body, approve=True, approvers=APPROVERS)
    assert proposal(session).status == "approved"
    name, sent = slack.calls[-1]
    assert name == "chat_update" and len(sent["blocks"]) == 1
    on_decision(session, slack, body, approve=False, approvers=APPROVERS)  # second click
    assert proposal(session).status == "approved"
    assert slack.names()[-2:] == ["chat_postEphemeral", "chat_update"]


def test_edit_then_the_old_button_is_refused(session: Session) -> None:
    open_issue(session)
    slack = FakeSlack()
    post_pending(session, slack, "C1")
    old = click("UOK", f"{proposal(session).id}:1")
    open_edit(session, slack, old, approvers=APPROVERS)
    view = slack.calls[-1][1]["view"]
    view["state"] = {"values": {"labels": {"choice": {"selected_options": [{"value": "bug"}]}}}}
    submit_edit(session, slack, view, "UOK", approvers=APPROVERS)
    assert (proposal(session).params, proposal(session).version) == ({"labels": ["bug"]}, 2)
    on_decision(session, slack, old, approve=True, approvers=APPROVERS)
    assert proposal(session).status == "pending"
    actions = session.execute(select(AuditLog.action)).scalars()
    assert list(actions) == ["proposal.edit"]


def test_app_builds_and_settings_split_approvers() -> None:
    settings = SlackSettings(
        bot_token=SecretStr("xoxb-test"),
        app_token=SecretStr("xapp-test"),
        channel_id="C1",
        approvers="U1, U2,",
    )
    assert settings.approver_ids() == {"U1", "U2"}
    assert build_app(settings, lambda: Session(), verify_token=False)
