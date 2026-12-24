from __future__ import annotations

from fastapi import APIRouter, Depends, Response

from ..config import Settings
from ..deps import get_optional_user, get_settings
from ..errors import not_found, validation
from ..services import catalog

router = APIRouter(prefix="/api/showtimes", tags=["catalog"])


@router.get("/{showtime_id}")
def get_showtime(showtime_id: int, settings: Settings = Depends(get_settings)):
    if showtime_id < 1:
        raise validation("showtime_id must be a positive integer")
    showtime = catalog.showtime_detail(settings, showtime_id)
    if showtime is None:
        raise not_found("Showtime not found")
    return showtime


@router.get("/{showtime_id}/seats")
def get_showtime_seats(
    showtime_id: int,
    response: Response,
    settings: Settings = Depends(get_settings),
    user: dict | None = Depends(get_optional_user),
):
    if showtime_id < 1:
        raise validation("showtime_id must be a positive integer")
    seat_map = catalog.seat_map(settings, showtime_id, user)
    if seat_map is None:
        raise not_found("Showtime not found")
    response.headers["Cache-Control"] = "no-store"
    return seat_map
