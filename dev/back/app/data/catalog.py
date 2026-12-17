"""Map data: zones and transit stations (riveo), events and Lovélo stations (velo pipeline, D31)."""
from datetime import datetime

import psycopg

from app.data.sources import VELO
from app.domain.geo import bank_of

NEARBY_EXTRA_M = 300  # stops this far beyond a zone's radius are still "nearby"

ZONE_COLUMNS = "zone_id, name, description, bank, lat, lon, radius_m, base_points"

# D2: an occurrence belongs to the nearest zone whose radius contains the event; cancelled events excluded.
OCCURRENCES_SQL = """
SELECT e.event_uid, e.title, e.keywords, e.venue_name, e.address, e.city, e.lat, e.lon, e.status, e.url,
       o.begin_ts, o.end_ts, z.zone_id
FROM "{velo}".event_occurrences o
JOIN "{velo}".events e USING (event_uid)
LEFT JOIN LATERAL (
    SELECT zone_id FROM zones
    WHERE e.lat IS NOT NULL AND distance_m(zones.lat, zones.lon, e.lat, e.lon) <= zones.radius_m
    ORDER BY distance_m(zones.lat, zones.lon, e.lat, e.lon)
    LIMIT 1
) z ON true
WHERE COALESCE(e.status, 1) <> 6  -- OpenAgenda status 6 = cancelled (D29)
  AND o.end_ts >= %(start)s AND o.begin_ts < %(end)s
""".replace("{velo}", VELO)


def list_zones(conn: psycopg.Connection) -> list[dict]:
    return conn.execute(f"SELECT {ZONE_COLUMNS} FROM zones ORDER BY name").fetchall()


def get_zone(conn: psycopg.Connection, zone_id: str, with_secret: bool = False) -> dict | None:
    cols = ZONE_COLUMNS + (", qr_secret" if with_secret else "")
    return conn.execute(f"SELECT {cols} FROM zones WHERE zone_id = %s", (zone_id,)).fetchone()


def list_occurrences(conn: psycopg.Connection, start: datetime, end: datetime, zone_id: str | None = None,
                     limit: int = 500) -> list[dict]:
    sql = f"SELECT * FROM ({OCCURRENCES_SQL}) q WHERE %(zone)s::text IS NULL OR zone_id = %(zone)s ORDER BY begin_ts, title LIMIT %(limit)s"
    return conn.execute(sql, {"start": start, "end": end, "zone": zone_id, "limit": limit}).fetchall()


def count_occurrences_by_zone(conn: psycopg.Connection, start: datetime, end: datetime) -> dict[str, int]:
    rows = conn.execute(
        f"SELECT zone_id, COUNT(*) AS n FROM ({OCCURRENCES_SQL}) q WHERE zone_id IS NOT NULL GROUP BY zone_id",
        {"start": start, "end": end},
    ).fetchall()
    return {r["zone_id"]: r["n"] for r in rows}


STOPS_SQL = """
SELECT * FROM (
    SELECT t.stop_id, t.kind, t.name, t.lat, t.lon, t.lines,
           NULL::int AS capacity, NULL::int AS bikes_available, NULL::int AS docks_available,
           NULL::timestamptz AS reported_at,
           (SELECT MIN(g.tag_id) FROM nfc_tags g WHERE g.stop_kind = 'transit' AND g.stop_id = t.stop_id AND g.active) AS tag_id
    FROM transit_stops t
    WHERE %(kind)s::text IS NULL OR t.kind = %(kind)s
    UNION ALL
    SELECT s.station_id, 'lovelo', s.name, s.lat, s.lon, '{}'::text[],
           s.capacity, st.bikes_available, st.docks_available, st.reported_at,
           (SELECT MIN(g.tag_id) FROM nfc_tags g WHERE g.stop_kind = 'lovelo' AND g.stop_id = s.station_id AND g.active)
    FROM "{velo}".lovelo_stations s
    LEFT JOIN LATERAL (
        SELECT bikes_available, docks_available, reported_at FROM "{velo}".lovelo_status
        WHERE station_id = s.station_id AND reported_at <= %(at)s ORDER BY reported_at DESC LIMIT 1
    ) st ON true
    WHERE %(kind)s::text IS NULL OR %(kind)s = 'lovelo'
) q
""".replace("{velo}", VELO)


def list_stops(conn: psycopg.Connection, at: datetime, kind: str | None, lat: float | None, lon: float | None,
               radius_m: float | None, limit: int = 200) -> list[dict]:
    if lat is None or lon is None:
        sql = f"SELECT *, NULL::float8 AS distance_m FROM ({STOPS_SQL}) s ORDER BY kind, name LIMIT %(limit)s"
    else:
        sql = f"""SELECT * FROM (SELECT *, distance_m(%(lat)s, %(lon)s, lat, lon) AS distance_m FROM ({STOPS_SQL}) s) d
                  WHERE distance_m <= %(radius)s ORDER BY distance_m LIMIT %(limit)s"""
    rows = conn.execute(sql, {"at": at, "kind": kind, "lat": lat, "lon": lon, "radius": radius_m, "limit": limit}).fetchall()
    for r in rows:
        r["has_tag"] = r["tag_id"] is not None
        r["bank"] = bank_of(r["lat"], r["lon"])
    return rows


def get_stop_location(conn: psycopg.Connection, stop_kind: str, stop_id: str) -> dict | None:
    if stop_kind == "transit":
        return conn.execute("SELECT name, lat, lon FROM transit_stops WHERE stop_id = %s", (stop_id,)).fetchone()
    return conn.execute(f'SELECT name, lat, lon FROM "{VELO}".lovelo_stations WHERE station_id = %s', (stop_id,)).fetchone()
