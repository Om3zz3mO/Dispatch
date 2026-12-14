"""Send a payload file to a running gateway, signed the way GitHub signs it."""

import argparse
import hashlib
import hmac
import sys
import uuid
from pathlib import Path

import httpx

from dispatch.settings import get_settings


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("payload", type=Path)
    parser.add_argument("--event", default="issues")
    parser.add_argument("--delivery-id", default=None)
    parser.add_argument("--url", default="http://127.0.0.1:8000/webhooks/github")
    args = parser.parse_args()

    secret = get_settings().webhook_secret
    if secret is None:
        print("DISPATCH_WEBHOOK_SECRET is not set")
        return 2
    body = args.payload.read_bytes()
    signature = hmac.new(secret.get_secret_value().encode(), body, hashlib.sha256).hexdigest()
    response = httpx.post(
        args.url,
        content=body,
        headers={
            "X-GitHub-Event": args.event,
            "X-GitHub-Delivery": args.delivery_id or str(uuid.uuid4()),
            "X-Hub-Signature-256": f"sha256={signature}",
            "Content-Type": "application/json",
        },
        timeout=10,
    )
    print(response.status_code, response.text)
    return 0 if response.status_code in (200, 202) else 1


if __name__ == "__main__":
    sys.exit(main())
