"""
Loop prevention for bi-directional sync.

When the bot creates a GitHub comment from a Slack reply, GitHub fires a webhook
for that comment. Without loop prevention, we'd post it back to Slack, which
would trigger another GitHub comment, and so on forever.

Strategy: maintain a short-lived cache of action fingerprints. Before performing
an action, record its fingerprint. When the resulting event arrives, check the
cache — if the fingerprint exists, skip the event and consume the fingerprint.
"""

import hashlib
import logging
import time
from collections import OrderedDict

logger = logging.getLogger(__name__)


class LoopGuard:
    def __init__(self, ttl_seconds: int = 60, max_size: int = 2000):
        self._cache: OrderedDict[str, float] = OrderedDict()
        self._ttl = ttl_seconds
        self._max_size = max_size

    def record(self, fingerprint: str) -> None:
        """Record that the bot is about to perform this action."""
        self._evict_expired()
        if len(self._cache) >= self._max_size:
            self._cache.popitem(last=False)
        self._cache[fingerprint] = time.monotonic()
        logger.debug("Loop guard recorded: %s", fingerprint)

    def check_and_consume(self, fingerprint: str) -> bool:
        """
        Check if this event was bot-originated.
        Returns True if the fingerprint was found (meaning we should skip this event).
        Consumes the fingerprint so it only matches once.
        """
        self._evict_expired()
        if fingerprint in self._cache:
            del self._cache[fingerprint]
            logger.debug("Loop guard matched (skipping): %s", fingerprint)
            return True
        return False

    def _evict_expired(self) -> None:
        now = time.monotonic()
        while self._cache:
            key, ts = next(iter(self._cache.items()))
            if now - ts > self._ttl:
                self._cache.pop(key)
            else:
                break


# Module-level singleton
loop_guard = LoopGuard()


def fingerprint_comment(repo: str, issue_number: int, body: str) -> str:
    body_hash = hashlib.sha256(body.strip().encode()).hexdigest()[:16]
    return f"comment:{repo}:{issue_number}:{body_hash}"


def fingerprint_label(
    repo: str, issue_number: int, label: str, action: str
) -> str:
    return f"label:{repo}:{issue_number}:{label}:{action}"


def fingerprint_state(repo: str, issue_number: int, state: str) -> str:
    return f"state:{repo}:{issue_number}:{state}"


def fingerprint_assign(repo: str, issue_number: int, username: str) -> str:
    return f"assign:{repo}:{issue_number}:{username}"
