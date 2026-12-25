from __future__ import annotations

import hashlib
import secrets
import threading
import time
from collections import defaultdict, deque

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

# Architecture §7: argon2id, explicit params.
_hasher = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=4, hash_len=32, salt_len=16)
# Verified against when the email is unknown, so timing does not reveal account existence.
_DUMMY_HASH = _hasher.hash("dummy-password-for-timing")

COOKIE_NAME = "ct_session"
LOGIN_FAIL_LIMIT = 10
LOGIN_FAIL_WINDOW_SECONDS = 600


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except VerifyMismatchError:
        return False


def verify_dummy(password: str) -> None:
    try:
        _hasher.verify(_DUMMY_HASH, password)
    except VerifyMismatchError:
        pass


def new_session_token() -> str:
    return secrets.token_urlsafe(32)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class LoginThrottle:
    """In-memory: >= 10 failed logins per normalized email in 10 min -> rate limited."""

    def __init__(self) -> None:
        self._failures: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def _prune(self, email: str, now: float) -> deque[float]:
        q = self._failures[email]
        while q and q[0] <= now - LOGIN_FAIL_WINDOW_SECONDS:
            q.popleft()
        return q

    def retry_after(self, email: str) -> int | None:
        now = time.monotonic()
        with self._lock:
            q = self._prune(email, now)
            if len(q) >= LOGIN_FAIL_LIMIT:
                return max(1, int(q[0] + LOGIN_FAIL_WINDOW_SECONDS - now) + 1)
            return None

    def record_failure(self, email: str) -> None:
        now = time.monotonic()
        with self._lock:
            q = self._prune(email, now)
            q.append(now)

    def reset(self, email: str) -> None:
        with self._lock:
            self._failures.pop(email, None)


login_throttle = LoginThrottle()
