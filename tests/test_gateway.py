import hashlib
import hmac
import json
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from dispatch import gateway
from dispatch.models import Delivery, Job
from dispatch.settings import Settings, get_settings

SECRET = "test-secret"  # noqa: S105 - dummy value for tests
ISSUE = {"action": "opened", "issue": {"number": 1, "title": "Synthetic", "body": "Synthetic."}}


def sign(body: bytes, secret: str = SECRET) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def headers(body: bytes, event: str = "issues", delivery: str | None = "d-1") -> dict[str, str]:
    h = {"X-GitHub-Event": event, "X-Hub-Signature-256": sign(body)}
    if delivery:
        h["X-GitHub-Delivery"] = delivery
    return h


def make_client(session: Session, secret: SecretStr | None) -> TestClient:
    gateway.app.dependency_overrides[gateway.get_session] = lambda: session
    gateway.app.dependency_overrides[get_settings] = lambda: Settings(
        database_url="postgresql+psycopg://unused", webhook_secret=secret
    )
    return TestClient(gateway.app)


@pytest.fixture
def client(session: Session) -> Iterator[TestClient]:
    yield make_client(session, SecretStr(SECRET))
    gateway.app.dependency_overrides.clear()


def stored(session: Session) -> tuple[int, int]:
    d = session.execute(select(func.count()).select_from(Delivery)).scalar_one()
    j = session.execute(select(func.count()).select_from(Job)).scalar_one()
    return d, j


def post(client: TestClient, body: bytes, **kw: object) -> tuple[int, dict[str, object]]:
    r = client.post("/webhooks/github", content=body, headers=headers(body, **kw))  # type: ignore[arg-type]
    return r.status_code, r.json()


def test_valid_issue_is_queued(client: TestClient, session: Session) -> None:
    body = json.dumps(ISSUE).encode()
    status, data = post(client, body)
    assert status == 202 and data["status"] == "queued"
    assert stored(session) == (1, 1)
    job = session.execute(select(Job)).scalar_one()
    assert job.kind == "triage" and job.status == "queued"


def test_same_delivery_twice_is_one_job(client: TestClient, session: Session) -> None:
    body = json.dumps(ISSUE).encode()
    assert post(client, body)[0] == 202
    status, data = post(client, body)
    assert status == 200 and data["status"] == "duplicate"
    assert stored(session) == (1, 1)


def test_bad_signatures_store_nothing(client: TestClient, session: Session) -> None:
    body = json.dumps(ISSUE).encode()
    base = {"X-GitHub-Event": "issues", "X-GitHub-Delivery": "d-1"}
    for sig in (sign(body, "wrong-secret"), "sha256=" + "0" * 64, "garbage", None):
        h = dict(base)
        if sig:
            h["X-Hub-Signature-256"] = sig
        assert client.post("/webhooks/github", content=body, headers=h).status_code == 401
    tampered = headers(body)
    assert client.post("/webhooks/github", content=body + b" ", headers=tampered).status_code == 401
    assert stored(session) == (0, 0)


def test_ping_and_unhandled_events_are_not_stored(client: TestClient, session: Session) -> None:
    body = b"{}"
    assert post(client, body, event="ping")[0] == 200
    status, data = post(client, body, event="push", delivery="d-2")
    assert status == 202 and data["status"] == "ignored"
    assert stored(session) == (0, 0)


def test_workflow_run_only_failures_are_queued(client: TestClient, session: Session) -> None:
    ok = json.dumps({"action": "completed", "workflow_run": {"conclusion": "success"}}).encode()
    bad = json.dumps({"action": "completed", "workflow_run": {"conclusion": "failure"}}).encode()
    assert post(client, ok, event="workflow_run", delivery="w-1")[1]["status"] == "ignored"
    assert post(client, bad, event="workflow_run", delivery="w-2")[1]["status"] == "queued"
    assert stored(session) == (1, 1)
    assert session.execute(select(Job)).scalar_one().kind == "ci_investigate"


def test_malformed_requests(client: TestClient, session: Session) -> None:
    assert post(client, b"not json")[0] == 400
    assert post(client, b"[1, 2]")[0] == 400
    assert post(client, b"{}", delivery=None)[0] == 400
    assert stored(session) == (0, 0)


def test_oversized_body(client: TestClient) -> None:
    body = b"x" * (gateway.MAX_BODY_BYTES + 1)
    assert client.post("/webhooks/github", content=body, headers=headers(body)).status_code == 413


def test_gateway_refuses_when_no_secret_is_configured(session: Session) -> None:
    client = make_client(session, None)
    try:
        body = json.dumps(ISSUE).encode()
        r = client.post("/webhooks/github", content=body, headers=headers(body))
        assert r.status_code == 503
        assert stored(session) == (0, 0)
    finally:
        gateway.app.dependency_overrides.clear()


def test_gateway_refuses_an_empty_secret(session: Session) -> None:
    client = make_client(session, SecretStr(""))
    try:
        body = json.dumps(ISSUE).encode()
        sig = "sha256=" + hmac.new(b"", body, hashlib.sha256).hexdigest()
        h = {"X-GitHub-Event": "issues", "X-GitHub-Delivery": "d-1", "X-Hub-Signature-256": sig}
        assert client.post("/webhooks/github", content=body, headers=h).status_code == 503
        assert stored(session) == (0, 0)
    finally:
        gateway.app.dependency_overrides.clear()
