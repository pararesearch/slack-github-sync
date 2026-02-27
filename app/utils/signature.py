"""GitHub webhook HMAC-SHA256 signature verification."""

import hashlib
import hmac

from app.config import get_settings


def verify_github_signature(payload_body: bytes, signature_header: str) -> bool:
    """
    Verify that a webhook payload was sent by GitHub.

    Args:
        payload_body: Raw request body bytes.
        signature_header: Value of the X-Hub-Signature-256 header.

    Returns:
        True if the signature is valid.
    """
    settings = get_settings()
    secret = settings.GITHUB_WEBHOOK_SECRET.encode("utf-8")

    expected_sig = (
        "sha256=" + hmac.new(secret, payload_body, hashlib.sha256).hexdigest()
    )

    return hmac.compare_digest(expected_sig, signature_header)
