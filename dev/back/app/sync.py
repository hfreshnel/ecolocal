"""Brings Riveo in line with what the pipelines loaded (D30, D31). Replayable; run after each pipeline load.

    python -m app.sync            # uses OWNER_URI

1. Transit stations: copied from Axel's transport schema (latest GTFS version), one per station_id, with their
   lines; metro when a calling route has mode 'metro'. Skipped while the transport schema is empty.
2. Signed NFC tags (D5): one per transit station and per Lovélo station of the velo pipeline, created when missing.
"""
import os
import secrets
import sys

import psycopg
import psycopg.rows

from app.config import get_settings
from app.data.sources import TRANSPORT, VELO, exists
from app.import_gtfs import load as load_transit

STATIONS_SQL = """
WITH v AS (SELECT gtfs_version FROM "{t}".feeds ORDER BY imported_at DESC, feed_end_date DESC LIMIT 1),
st AS (
    SELECT DISTINCT ON (s.station_id) s.station_id, s.stop_name, s.stop_lat, s.stop_lon
    FROM "{t}".stops s JOIN v USING (gtfs_version)
    ORDER BY s.station_id, s.location_type DESC, s.stop_id
),
calls AS ({calls}),
ln AS (
    SELECT c.station_id,
           array_agg(DISTINCT COALESCE(r.route_short_name, r.route_long_name, r.route_id)) AS lines,
           bool_or(r.mode = 'metro') AS metro
    FROM calls c JOIN "{t}".routes r USING (gtfs_version, route_id)
    GROUP BY c.station_id
)
SELECT 'astuce-' || st.station_id, st.stop_name, CASE WHEN ln.metro THEN 'metro' ELSE 'bus' END,
       ln.lines, st.stop_lat, st.stop_lon
FROM st JOIN ln USING (station_id)
"""
# Lighter path through the per-hour service profiles; falls back to the raw timetable.
CALLS_PROFILES = 'SELECT DISTINCT p.gtfs_version, p.station_id, p.route_id FROM "{t}".service_profiles p JOIN v USING (gtfs_version)'
CALLS_TIMETABLE = """SELECT DISTINCT t.gtfs_version, s.station_id, t.route_id
    FROM "{t}".stop_times x JOIN v USING (gtfs_version)
    JOIN "{t}".trips t ON t.gtfs_version = x.gtfs_version AND t.trip_id = x.trip_id
    JOIN "{t}".stops s ON s.gtfs_version = x.gtfs_version AND s.stop_id = x.stop_id"""


def transit_stations(conn: psycopg.Connection) -> list[tuple]:
    if not exists(conn, f'"{TRANSPORT}".feeds') or not exists(conn, f'"{TRANSPORT}".stops'):
        return []
    with conn.cursor(row_factory=psycopg.rows.tuple_row) as cur:
        has_profiles = cur.execute(f'SELECT EXISTS (SELECT 1 FROM "{TRANSPORT}".service_profiles)').fetchone()[0]
        calls = CALLS_PROFILES if has_profiles else CALLS_TIMETABLE
        return cur.execute(STATIONS_SQL.replace("{calls}", calls).replace("{t}", TRANSPORT)).fetchall()


def sync(conn: psycopg.Connection) -> dict:
    out = {}
    stations = transit_stations(conn)
    if stations:
        out.update({f"transit_{k}": v for k, v in load_transit(conn, stations).items()})
    # Stations already in riveo.transit_stops (GTFS import, demo seed) without a tag get one.
    with conn.cursor(row_factory=psycopg.rows.tuple_row) as cur:
        bare = [r[0] for r in cur.execute("""SELECT t.stop_id FROM transit_stops t WHERE NOT EXISTS (
            SELECT 1 FROM nfc_tags g WHERE g.stop_kind = 'transit' AND g.stop_id = t.stop_id)""")]
    for sid in bare:
        conn.execute("INSERT INTO nfc_tags (tag_id, stop_kind, stop_id, aes_key) VALUES (%s, 'transit', %s, %s)",
                     (secrets.token_hex(7).upper(), sid, secrets.token_bytes(16)))
    out["transit_tags_created"] = len(bare)
    if exists(conn, f'"{VELO}".lovelo_stations'):
        with conn.cursor(row_factory=psycopg.rows.tuple_row) as cur:
            missing = [r[0] for r in cur.execute(f"""
                SELECT s.station_id FROM "{VELO}".lovelo_stations s
                WHERE NOT EXISTS (SELECT 1 FROM nfc_tags g WHERE g.stop_kind = 'lovelo' AND g.stop_id = s.station_id)""")]
        for sid in missing:
            conn.execute("INSERT INTO nfc_tags (tag_id, stop_kind, stop_id, aes_key) VALUES (%s, 'lovelo', %s, %s)",
                         (secrets.token_hex(7).upper(), sid, secrets.token_bytes(16)))
        out["lovelo_tags_created"] = len(missing)
    return out


def main() -> None:
    get_settings()
    url = os.getenv("OWNER_URI")
    if not url:
        sys.exit("OWNER_URI manquant.")
    with psycopg.connect(url) as conn:
        print(sync(conn))
        conn.commit()


if __name__ == "__main__":
    main()
