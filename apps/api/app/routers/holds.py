from __future__ import annotations

import json
import re

from fastapi import APIRouter, Depends, Request, Response

from ..config import Settings
from ..deps import get_current_user, get_settings
from ..errors import validation
from ..schemas import CreateHoldRequest
from ..services import holds as holds_service
from ..services import payments

router = APIRouter(prefix="/api/holds", tags=["holds"])

ID_RE = re.compile(r"^[0-9a-f]{32}$")


def _check_id(hold_id: str) -> None:
    if not ID_RE.match(hold_id):
        raise validation("hold_id must be a 32-character lowercase hex id", "hold_id")


@router.post("", status_code=201)
def create_hold(
    data: CreateHoldRequest,
    response: Response,
    settings: Settings = Depends(get_settings),
    user: dict = Depends(get_current_user),
):
    response.headers["Cache-Control"] = "no-store"
    return holds_service.create_hold(settings, user, data)


@router.get("/{hold_id}")
def get_hold(
    hold_id: str,
    response: Response,
    settings: Settings = Depends(get_settings),
    user: dict = Depends(get_current_user),
):
    _check_id(hold_id)
    response.headers["Cache-Control"] = "no-store"
    return holds_service.get_hold(settings, user, hold_id)


@router.delete("/{hold_id}")
def release_hold(
    hold_id: str,
    response: Response,
    settings: Settings = Depends(get_settings),
    user: dict = Depends(get_current_user),
):
    _check_id(hold_id)
    response.headers["Cache-Control"] = "no-store"
    return holds_service.release_hold(settings, user, hold_id)


async def _read_pay_body(request: Request) -> dict:
    raw = await request.body()
    if not raw.strip():
        return {}
    try:
        body = json.loads(raw)
    except json.JSONDecodeError:
        raise validation("request body must be valid JSON")
    if not isinstance(body, dict):
        raise validation("request body must be a JSON object")
    return body


@router.post("/{hold_id}/pay", status_code=201)
async def pay_hold(
    hold_id: str,
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),
    user: dict = Depends(get_current_user),
):
    _check_id(hold_id)
    body = await _read_pay_body(request)
    simulate_failure = body.get("simulate_failure", False)
    # Strict boolean: the contract freezes this flag as a boolean (AC-27).
    if not isinstance(simulate_failure, bool):
        raise validation("simulate_failure must be a boolean", "simulate_failure")
    response.headers["Cache-Control"] = "no-store"
    return payments.pay_hold(settings, user, hold_id, simulate_failure)
