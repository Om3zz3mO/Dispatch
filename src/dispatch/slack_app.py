"""Slack approvals over Socket Mode: post pending proposals, then record approve, reject or edit.

Only users listed in SLACK_APPROVERS can decide. Clicking a button proves nothing about who may
act, and everyone in the channel can see the buttons.
"""

import threading
from collections.abc import Callable
from typing import Any

import structlog
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler
from sqlalchemy import select
from sqlalchemy.orm import Session

from dispatch.db import new_session
from dispatch.models import Delivery, Job, Proposal
from dispatch.proposals import ALLOWED_LABELS, StaleProposalError, decide, edit_labels

log = structlog.get_logger()

SessionFactory = Callable[[], Session]
STALE = "That proposal changed or was already decided. The message now shows its current state."


class SlackSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="SLACK_", env_file=".env", extra="ignore", hide_input_in_errors=True
    )

    bot_token: SecretStr
    app_token: SecretStr
    channel_id: str
    approvers: str = ""

    def approver_ids(self) -> frozenset[str]:
        return frozenset(x.strip() for x in self.approvers.split(",") if x.strip())


def escape(text: str) -> str:
    """Issue text is untrusted: stop it from creating mentions or links in Slack."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _button(label: str, action_id: str, value: str) -> dict[str, Any]:
    text = {"type": "plain_text", "text": label}
    return {"type": "button", "text": text, "action_id": action_id, "value": value}


def render(proposal: Proposal, title: str) -> tuple[str, list[dict[str, Any]]]:
    ref = f"{proposal.repo}#{proposal.issue_number}"
    url = f"https://github.com/{proposal.repo}/issues/{proposal.issue_number}"
    labels = ", ".join(proposal.params["labels"])
    body = f"*<{url}|{escape(ref)}>*  {escape(title[:200])}\nAdd labels: *{escape(labels)}*"
    if proposal.status != "pending":
        body += f"\n_{proposal.status} by <@{proposal.decided_by}>_"
    blocks: list[dict[str, Any]] = [{"type": "section", "text": {"type": "mrkdwn", "text": body}}]
    if proposal.status == "pending":
        value = f"{proposal.id}:{proposal.version}"
        blocks.append(
            {
                "type": "actions",
                "elements": [
                    _button("Approve", "proposal_approve", value),
                    _button("Reject", "proposal_reject", value),
                    _button("Edit", "proposal_edit", value),
                ],
            }
        )
    return f"Proposal for {ref}", blocks


def issue_title(session: Session, proposal: Proposal) -> str:
    stmt = (
        select(Delivery.payload)
        .join(Job, Job.delivery_pk == Delivery.id)
        .where(Job.id == proposal.job_id)
    )
    payload = session.execute(stmt).scalar_one_or_none() or {}
    return str(payload.get("issue", {}).get("title", ""))


def post_pending(session: Session, client: Any, channel: str) -> int:
    """Post proposals that have no Slack message yet. A crash between posting and saving can
    post one twice; deciding it once still settles both messages' buttons."""
    sent = 0
    while True:
        stmt = (
            select(Proposal)
            .where(Proposal.status == "pending", Proposal.slack_ts.is_(None))
            .order_by(Proposal.id)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        proposal = session.execute(stmt).scalar_one_or_none()
        if proposal is None:
            session.rollback()
            return sent
        text, blocks = render(proposal, issue_title(session, proposal))
        response = client.chat_postMessage(channel=channel, text=text, blocks=blocks)
        proposal.slack_channel = response["channel"]
        proposal.slack_ts = response["ts"]
        session.commit()
        sent += 1


def _refresh(session: Session, client: Any, proposal_id: int) -> None:
    proposal = session.get(Proposal, proposal_id, populate_existing=True)
    if proposal is None or proposal.slack_ts is None:
        return
    text, blocks = render(proposal, issue_title(session, proposal))
    client.chat_update(
        channel=proposal.slack_channel, ts=proposal.slack_ts, text=text, blocks=blocks
    )


def _tell(client: Any, channel: str, user: str, text: str) -> None:
    client.chat_postEphemeral(channel=channel, user=user, text=text)


def _parse(value: str) -> tuple[int, int]:
    proposal_id, version = value.split(":")
    return int(proposal_id), int(version)


def on_decision(
    session: Session,
    client: Any,
    body: dict[str, Any],
    *,
    approve: bool,
    approvers: frozenset[str],
) -> None:
    user, channel = body["user"]["id"], body["channel"]["id"]
    if user not in approvers:
        _tell(client, channel, user, "You are not on the approver list.")
        return
    proposal_id, version = _parse(body["actions"][0]["value"])
    try:
        decide(session, proposal_id, approve=approve, actor=user, version=version)
    except StaleProposalError:
        _tell(client, channel, user, STALE)
    _refresh(session, client, proposal_id)


def open_edit(
    session: Session, client: Any, body: dict[str, Any], *, approvers: frozenset[str]
) -> None:
    user, channel = body["user"]["id"], body["channel"]["id"]
    if user not in approvers:
        _tell(client, channel, user, "You are not on the approver list.")
        return
    value = body["actions"][0]["value"]
    proposal_id, version = _parse(value)
    proposal = session.get(Proposal, proposal_id, populate_existing=True)
    if proposal is None or proposal.status != "pending" or proposal.version != version:
        _tell(client, channel, user, STALE)
        _refresh(session, client, proposal_id)
        return

    def option(name: str) -> dict[str, Any]:
        return {"text": {"type": "plain_text", "text": name}, "value": name}

    client.views_open(
        trigger_id=body["trigger_id"],
        view={
            "type": "modal",
            "callback_id": "proposal_edit_submit",
            "private_metadata": value,
            "title": {"type": "plain_text", "text": "Edit labels"},
            "submit": {"type": "plain_text", "text": "Save"},
            "blocks": [
                {
                    "type": "input",
                    "block_id": "labels",
                    "label": {"type": "plain_text", "text": "Labels"},
                    "element": {
                        "type": "multi_static_select",
                        "action_id": "choice",
                        "options": [option(n) for n in sorted(ALLOWED_LABELS)],
                        "initial_options": [option(n) for n in proposal.params["labels"]],
                    },
                }
            ],
        },
    )


def submit_edit(
    session: Session,
    client: Any,
    view: dict[str, Any],
    user: str,
    *,
    approvers: frozenset[str],
) -> None:
    if user not in approvers:
        return
    proposal_id, version = _parse(view["private_metadata"])
    chosen = view["state"]["values"]["labels"]["choice"]["selected_options"]
    try:
        edit_labels(session, proposal_id, [o["value"] for o in chosen], actor=user, version=version)
    except StaleProposalError:
        log.warning("edit_refused_stale", proposal_id=proposal_id)
    _refresh(session, client, proposal_id)


def build_app(
    settings: SlackSettings, sessions: SessionFactory, *, verify_token: bool = True
) -> App:
    app = App(token=settings.bot_token.get_secret_value(), token_verification_enabled=verify_token)
    approvers = settings.approver_ids()

    def register(action_id: str, approve: bool) -> None:
        @app.action(action_id)
        def handle(ack: Any, body: dict[str, Any], client: Any) -> None:
            ack()  # Slack wants an answer within three seconds
            with sessions() as session:
                on_decision(session, client, body, approve=approve, approvers=approvers)

    register("proposal_approve", True)
    register("proposal_reject", False)

    @app.action("proposal_edit")
    def edit(ack: Any, body: dict[str, Any], client: Any) -> None:
        ack()
        with sessions() as session:
            open_edit(session, client, body, approvers=approvers)

    @app.view("proposal_edit_submit")
    def submit(ack: Any, body: dict[str, Any], view: dict[str, Any], client: Any) -> None:
        ack()
        with sessions() as session:
            submit_edit(session, client, view, body["user"]["id"], approvers=approvers)

    return app


def main() -> None:
    settings = SlackSettings()  # type: ignore[call-arg]
    if not settings.approver_ids():
        raise SystemExit("SLACK_APPROVERS is empty: nobody could approve anything")
    app = build_app(settings, new_session)
    stop = threading.Event()

    def notify() -> None:
        while not stop.is_set():
            try:
                with new_session() as session:
                    post_pending(session, app.client, settings.channel_id)
            except Exception as exc:  # Slack or the database is down: try again
                log.error("notify_failed", error=type(exc).__name__)
            stop.wait(2.0)

    threading.Thread(target=notify, daemon=True).start()
    handler = SocketModeHandler(app, settings.app_token.get_secret_value())
    handler.connect()  # type: ignore[no-untyped-call]
    log.info("slack_app_started", approvers=len(settings.approver_ids()))
    try:
        while not stop.wait(1.0):  # a short wait, so Ctrl+C works on Windows too
            pass
    except KeyboardInterrupt:
        log.info("slack_app_stopping")
    finally:
        stop.set()
        handler.close()  # type: ignore[no-untyped-call]


if __name__ == "__main__":
    main()
