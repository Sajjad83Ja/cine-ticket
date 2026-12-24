from __future__ import annotations

from fastapi import APIRouter, Depends, Response

from ..config import Settings
from ..deps import get_current_user, get_settings
from ..errors import validation
from ..services import payments

router = APIRouter(prefix="/api/bookings", tags=["bookings"])


@router.get("")
def list_bookings(
    response: Response,
    settings: Settings = Depends(get_settings),
    user: dict = Depends(get_current_user),
):
    response.headers["Cache-Control"] = "no-store"
    return {"bookings": payments.list_bookings(settings, user)}


@router.get("/{booking_id}")
def get_booking(
    booking_id: str,
    response: Response,
    settings: Settings = Depends(get_settings),
    user: dict = Depends(get_current_user),
):
    if len(booking_id) != 32:
        raise validation("booking_id must be a 32-character lowercase hex id", "booking_id")
    response.headers["Cache-Control"] = "no-store"
    return payments.get_booking(settings, user, booking_id)
