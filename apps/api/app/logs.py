from __future__ import annotations

import json
import logging

logger = logging.getLogger("cineticket")
if not logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(_handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False


def log_event(event: str, **fields: object) -> None:
    """Structured single-line log. Never pass passwords, tokens or full emails."""
    logger.info(json.dumps({"event": event, **fields}))


def mask_email(email: str) -> str:
    local, _, domain = email.partition("@")
    return f"{local[:1]}***@{domain}"
