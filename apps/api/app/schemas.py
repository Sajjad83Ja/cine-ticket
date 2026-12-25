from __future__ import annotations

import re

from pydantic import BaseModel, ConfigDict, Field, field_validator

SEAT_ID_RE = re.compile(r"^R[1-8]-S([1-9]|10)$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MAX_HOLD_SEATS = 6
# SQLite INTEGER is signed 64-bit; larger ints raise OverflowError when bound.
MAX_SQLITE_INT = 2**63 - 1


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    display_name: str
    email: str
    password: str

    @field_validator("display_name")
    @classmethod
    def _name(cls, v: str) -> str:
        v = v.strip()
        if not 1 <= len(v) <= 60:
            raise ValueError("display_name must be 1 to 60 characters")
        return v

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        v = v.strip().lower()
        if len(v) > 254 or not EMAIL_RE.match(v):
            raise ValueError("email is not valid")
        return v

    @field_validator("password")
    @classmethod
    def _password(cls, v: str) -> str:
        if not 8 <= len(v) <= 128:
            raise ValueError("password must be 8 to 128 characters")
        return v


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    email: str
    password: str

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        v = v.strip().lower()
        if len(v) > 254 or not EMAIL_RE.match(v):
            raise ValueError("email is not valid")
        return v

    @field_validator("password")
    @classmethod
    def _password(cls, v: str) -> str:
        if not 1 <= len(v) <= 128:
            raise ValueError("password must be 1 to 128 characters")
        return v


class CreateHoldRequest(BaseModel):
    """Validated by the holds service in a fixed order: >6 is a 409, not a 400."""

    model_config = ConfigDict(extra="ignore")

    showtime_id: int = Field(ge=1, le=MAX_SQLITE_INT)
    seat_ids: list[str]


class PayRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    simulate_failure: bool = False
