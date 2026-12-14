import hashlib
import hmac

PREFIX = "sha256="


def verify_signature(secret: bytes, body: bytes, header: str | None) -> bool:
    """Check GitHub's X-Hub-Signature-256 over the raw body, in constant time."""
    if not header or not header.startswith(PREFIX):
        return False
    expected = hmac.new(secret, body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected.encode(), header[len(PREFIX) :].encode())
