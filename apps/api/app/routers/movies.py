from __future__ import annotations

from fastapi import APIRouter, Depends

from ..config import Settings
from ..deps import get_settings
from ..errors import not_found, validation
from ..schemas import MAX_SQLITE_INT
from ..services import catalog

router = APIRouter(prefix="/api/movies", tags=["catalog"])


@router.get("")
def list_movies(settings: Settings = Depends(get_settings)):
    return {"movies": catalog.list_movies(settings)}


@router.get("/{movie_id}")
def get_movie(movie_id: int, settings: Settings = Depends(get_settings)):
    if not 1 <= movie_id <= MAX_SQLITE_INT:
        raise validation("movie_id must be a positive integer")
    movie = catalog.movie_detail(settings, movie_id)
    if movie is None:
        raise not_found("Movie not found")
    return movie
