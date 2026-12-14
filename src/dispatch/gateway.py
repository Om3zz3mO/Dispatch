import json
from collections.abc import Iterator
from typing import Annotated, Any

from fastapi import Depends, FastAPI, Header, Request
from fastapi.exceptions import HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from dispatch.db import new_session
from dispatch.queue import enqueue
from dispatch.settings import Settings, get_settings
from dispatch.signature import verify_signature

MAX_BODY_BYTES = 2_000_000
EVENT_KINDS = {"issues": "triage", "issue_comment": "comment", "workflow_run": "ci_investigate"}

app = FastAPI(title="dispatch gateway")


def get_session() -> Iterator[Session]:
    with new_session() as session:
        yield session


def webhook_secret(settings: Annotated[Settings, Depends(get_settings)]) -> bytes:
    secret = "" if settings.webhook_secret is None else settings.webhook_secret.get_secret_value()
    if not secret:
        raise HTTPException(status_code=503, detail="webhook secret not configured")
    return secret.encode()


def wants(event: str, payload: dict[str, Any]) -> bool:
    if event == "workflow_run":
        run = payload.get("workflow_run")
        return (
            payload.get("action") == "completed"
            and isinstance(run, dict)
            and run.get("conclusion") == "failure"
        )
    return True


def reply(code: int, /, **content: object) -> JSONResponse:
    return JSONResponse(status_code=code, content=content)


@app.post("/webhooks/github")
async def github_webhook(
    request: Request,
    session: Annotated[Session, Depends(get_session)],
    secret: Annotated[bytes, Depends(webhook_secret)],
    x_github_event: Annotated[str | None, Header()] = None,
    x_github_delivery: Annotated[str | None, Header()] = None,
    x_hub_signature_256: Annotated[str | None, Header()] = None,
) -> JSONResponse:
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > MAX_BODY_BYTES:
        return reply(413, error="payload too large")
    body = await request.body()
    if len(body) > MAX_BODY_BYTES:
        return reply(413, error="payload too large")
    if not verify_signature(secret, body, x_hub_signature_256):
        return reply(401, error="invalid signature")
    if not x_github_event or not x_github_delivery:
        return reply(400, error="missing event or delivery header")
    if x_github_event == "ping":
        return reply(200, status="pong")
    kind = EVENT_KINDS.get(x_github_event)
    if kind is None:
        return reply(202, status="ignored")
    try:
        payload = json.loads(body)
    except ValueError:
        return reply(400, error="invalid json")
    if not isinstance(payload, dict):
        return reply(400, error="payload must be an object")
    if not wants(x_github_event, payload):
        return reply(202, status="ignored")
    job_id = await run_in_threadpool(
        enqueue,
        session,
        delivery_id=x_github_delivery,
        event=x_github_event,
        payload=payload,
        kind=kind,
    )
    if job_id is None:
        return reply(200, status="duplicate")
    return reply(202, status="queued", job_id=job_id)
