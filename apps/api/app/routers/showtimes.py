from __future__ import annotations

from fastapi import APIRouter, Depends, Response

from ..config import Settings
from ..deps import get_optional_user, get_settings
from ..errors import not_found, validation
from ..schemas import MAX_SQLITE_INT
from ..services import catalog

router = APIRouter(prefix="/api/showtimes", tags=["catalog"])


def _check_id(showtime_id: int) -> None:
    if not 1 <= showtime_id <= MAX_SQLITE_INT:
        raise validation("showtime_id must be a positive integer")


@router.get("/{showtime_id}")
def get_showtime(showtime_id: int, settings: Settings = Depends(get_settings)):
    _check_id(showtime_id)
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
    _check_id(showtime_id)
    seat_map = catalog.seat_map(settings, showtime_id, user)
    if seat_map is None:
        raise not_found("Showtime not found")
    response.headers["Cache-Control"] = "no-store"
    return seat_map
