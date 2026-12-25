from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

API_DIR = Path(__file__).resolve().parents[1]
APPS_DIR = API_DIR.parent
DEFAULT_DB_PATH = API_DIR / "data" / "cineticket.db"
DEFAULT_WEB_DIST = APPS_DIR / "web" / "dist"


@dataclass(frozen=True)
class Settings:
    db_path: Path = DEFAULT_DB_PATH
    cookie_secure: bool = False
    web_dist: Path = DEFAULT_WEB_DIST
    session_ttl_seconds: int = 604800
    hold_ttl_seconds: int = 600
    sweep_interval_seconds: float = 30.0
    seed_on_startup: bool = True

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            db_path=Path(os.environ.get("CT_DB_PATH") or DEFAULT_DB_PATH),
            cookie_secure=os.environ.get("CT_COOKIE_SECURE", "0") == "1",
            web_dist=Path(os.environ.get("CT_WEB_DIST") or DEFAULT_WEB_DIST),
        )
