"""Replaces the generated bus and metro stops with the official Astuce network (D30).

    python -m app.import_gtfs PATH        # PATH = GTFS folder or .zip (the feed Axel's transport schema is built from)

One stop per station (GTFS parent_station, as Axel's transport.stops.station_id), with the lines that call
there. Metro = route_type 0 or 1, everything else = bus. Each new station gets a signed NFC tag (D5).
Passages keep their history: old stops and tags are deactivated, never deleted.
"""
import csv
import io
import os
import secrets
import sys
import zipfile
from collections import defaultdict

import psycopg

from app.config import get_settings


def _reader(path: str, name: str):
    if path.endswith(".zip"):
        z = zipfile.ZipFile(path)
        return csv.DictReader(io.TextIOWrapper(z.open(name), encoding="utf-8-sig"))
    return csv.DictReader(open(os.path.join(path, name), encoding="utf-8-sig"))


def read_stations(path: str) -> list[tuple]:
    stops = list(_reader(path, "stops.txt"))
    station_of = {s["stop_id"]: (s.get("parent_station") or s["stop_id"]) for s in stops}
    routes = {r["route_id"]: r for r in _reader(path, "routes.txt")}
    route_of_trip = {t["trip_id"]: t["route_id"] for t in _reader(path, "trips.txt")}
    lines: dict[str, set] = defaultdict(set)
    for st in _reader(path, "stop_times.txt"):
        rid = route_of_trip.get(st["trip_id"])
        if rid and st["stop_id"] in station_of:
            lines[station_of[st["stop_id"]]].add(rid)
    by_id = {s["stop_id"]: s for s in stops}
    out = []
    for sid, rids in lines.items():
        s = by_id.get(sid)
        if not s:
            continue
        rs = [routes[r] for r in rids if r in routes]
        kind = "metro" if any(r.get("route_type") in ("0", "1") for r in rs) else "bus"
        names = sorted({(r.get("route_short_name") or r.get("route_long_name") or r["route_id"]).strip() for r in rs})
        out.append((f"astuce-{sid}", s["stop_name"].strip(), kind, names, float(s["stop_lat"]), float(s["stop_lon"])))
    return out


def load(conn: psycopg.Connection, stations: list[tuple]) -> dict:
    conn.execute("UPDATE nfc_tags SET active = false WHERE stop_kind = 'transit' AND stop_id NOT LIKE 'astuce-%'")
    for row in stations:
        conn.execute("""INSERT INTO transit_stops (stop_id, name, kind, lines, lat, lon) VALUES (%s, %s, %s, %s, %s, %s)
                        ON CONFLICT (stop_id) DO UPDATE SET name = EXCLUDED.name, kind = EXCLUDED.kind,
                        lines = EXCLUDED.lines, lat = EXCLUDED.lat, lon = EXCLUDED.lon""", row)
        conn.execute("""INSERT INTO nfc_tags (tag_id, stop_kind, stop_id, aes_key)
                        SELECT %s, 'transit', %s, %s
                        WHERE NOT EXISTS (SELECT 1 FROM nfc_tags WHERE stop_kind = 'transit' AND stop_id = %s)""",
                     (secrets.token_hex(7).upper(), row[0], secrets.token_bytes(16), row[0]))
    # Generated stops without passages disappear from the map; those used by passages stay for history.
    conn.execute("""DELETE FROM transit_stops t WHERE t.stop_id NOT LIKE 'astuce-%'
                    AND NOT EXISTS (SELECT 1 FROM nfc_tags g JOIN passages p ON p.transport_tag_id = g.tag_id
                                    WHERE g.stop_kind = 'transit' AND g.stop_id = t.stop_id)""")
    return {"stations": len(stations), "metro": sum(r[2] == "metro" for r in stations)}


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    get_settings()
    url = os.getenv("OWNER_URI")
    if not url:
        sys.exit("OWNER_URI manquant.")
    stations = read_stations(sys.argv[1])
    with psycopg.connect(url) as conn:
        print(load(conn, stations))
        conn.commit()


if __name__ == "__main__":
    main()
