"""Map routes: zones, events and stops."""
from datetime import datetime, time, timedelta
from typing import Literal

import psycopg
from fastapi import APIRouter, Depends, Query

from app.api.schemas import EventOut, StopOut, ZoneDetailOut, ZoneOut, errors
from app.data import catalog
from app.data.affluence import zone_affluence
from app.data.db import get_conn
from app.domain.clock import PARIS, utc_now
from app.domain.errors import ApiError

router = APIRouter(tags=["carte"])


def _paris_days(now: datetime, days: int) -> tuple[datetime, datetime]:
    start = datetime.combine(now.astimezone(PARIS).date(), time.min, PARIS)
    return start, start + timedelta(days=days)


def _event(o: dict) -> dict:
    return {
        "event_uid": o["event_uid"], "title": o["title"], "keywords": o["keywords"] or [],
        "venue_name": o["venue_name"], "address": o["address"], "city": o["city"],
        "lat": o["lat"], "lon": o["lon"], "status": o["status"], "url": o["url"],
        "begins_at": o["begin_ts"], "ends_at": o["end_ts"], "zone_id": o["zone_id"],
    }


def _zone(z: dict, affluence, events_today: int) -> dict:
    a = affluence.as_dict()
    return {**z, "affluence": a, "multiplier_preview": a["tier"], "points_preview": z["base_points"] * a["tier"],
            "events_today": events_today}


@router.get("/zones", response_model=list[ZoneOut])
def list_zones(conn: psycopg.Connection = Depends(get_conn), now: datetime = Depends(utc_now)) -> list[dict]:
    """Zones de la carte, avec l'affluence du moment et le multiplicateur qu'on obtiendrait en ouvrant un passage
    (hors bonus « autre rive »)."""
    affluence = zone_affluence(conn, now)
    start, end = _paris_days(now, 1)
    counts = catalog.count_occurrences_by_zone(conn, max(start, now), end)
    return [_zone(z, affluence[z["zone_id"]], counts.get(z["zone_id"], 0)) for z in catalog.list_zones(conn)]


@router.get("/zones/{zone_id}", response_model=ZoneDetailOut, responses=errors((404, "zone_not_found")))
def get_zone(zone_id: str, conn: psycopg.Connection = Depends(get_conn), now: datetime = Depends(utc_now)) -> dict:
    """Fiche d'une zone : affluence, événements d'aujourd'hui et de demain, arrêts proches."""
    zone = catalog.get_zone(conn, zone_id)
    if zone is None:
        raise ApiError(404, "zone_not_found", "Zone introuvable.")
    affluence = zone_affluence(conn, now, [zone_id])[zone_id]
    start, end = _paris_days(now, 2)
    events = [_event(o) for o in catalog.list_occurrences(conn, max(start, now), end, zone_id)]
    stops = catalog.list_stops(conn, now, None, zone["lat"], zone["lon"], zone["radius_m"] + catalog.NEARBY_EXTRA_M)
    today_end = _paris_days(now, 1)[1]
    return {**_zone(zone, affluence, sum(1 for e in events if e["begins_at"] < today_end)),
            "events": events, "stops": stops}


@router.get("/events", response_model=list[EventOut], responses=errors((422, "invalid_period")))
def list_events(
    start: datetime | None = Query(default=None, alias="from", description="Début (ISO 8601). Par défaut : maintenant."),
    end: datetime | None = Query(default=None, alias="to", description="Fin. Par défaut : début + 48 h."),
    zone_id: str | None = None,
    limit: int = Query(default=200, ge=1, le=1000),
    conn: psycopg.Connection = Depends(get_conn),
    now: datetime = Depends(utc_now),
) -> list[dict]:
    """Occurrences d'événements (pipeline OpenAgenda) d'une période, rattachées à leur zone ; annulés exclus."""
    start = start or now
    end = end or start + timedelta(hours=48)
    if end <= start:
        raise ApiError(422, "invalid_period", "La fin doit être après le début.")
    return [_event(o) for o in catalog.list_occurrences(conn, start, end, zone_id, limit)]


@router.get("/stops", response_model=list[StopOut], responses=errors((422, "invalid_position")))
def list_stops(
    kind: Literal["bus", "metro", "lovelo"] | None = None,
    lat: float | None = Query(default=None, ge=-90, le=90),
    lon: float | None = Query(default=None, ge=-180, le=180),
    radius_m: float = Query(default=1000, gt=0, le=20000),
    limit: int = Query(default=200, ge=1, le=1000),
    conn: psycopg.Connection = Depends(get_conn),
    now: datetime = Depends(utc_now),
) -> list[dict]:
    """Arrêts de bus et de métro et stations Lovélo (vélos et places au dernier relevé), filtrés par type
    et par distance autour d'un point."""
    if (lat is None) != (lon is None):
        raise ApiError(422, "invalid_position", "Donnez lat et lon ensemble.")
    return catalog.list_stops(conn, now, kind, lat, lon, radius_m, limit)
