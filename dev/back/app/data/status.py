"""What each pipeline has loaded, for the console (D31). Cheap on a 15 GB base: estimates for big tables,
latest reading found station by station through the primary keys."""
import psycopg

from app.data.sources import COUNTERS, TRANSPORT, VELO, exists


def _one(conn: psycopg.Connection, sql: str):
    row = conn.execute(sql).fetchone()
    return None if row is None else next(iter(row.values()))


def _estimate(conn: psycopg.Connection, qualified: str) -> int:
    # reltuples is -1 until the first ANALYZE; the live-tuple counter is kept up to date by every write.
    n = _one(conn, f"""SELECT GREATEST(c.reltuples::bigint, COALESCE(st.n_live_tup, 0)) FROM pg_class c
                       LEFT JOIN pg_stat_all_tables st ON st.relid = c.oid WHERE c.oid = to_regclass('{qualified}')""")
    return max(int(n or 0), 0)


def sources(conn: psycopg.Connection) -> list[dict]:
    out = []
    v = f'"{VELO}"'
    if exists(conn, f"{v}.lovelo_stations"):
        out.append({"source": "velo", "label": "Pipeline vélo (Pena)", "schema": VELO, "loaded": True, "figures": {
            "stations_lovelo": _one(conn, f"SELECT COUNT(*) FROM {v}.lovelo_stations"),
            "releves_lovelo_estimes": _estimate(conn, f"{VELO}.lovelo_status"),
            "dernier_releve": _one(conn, f"""SELECT MAX(r.reported_at) FROM {v}.lovelo_stations s, LATERAL (
                SELECT reported_at FROM {v}.lovelo_status WHERE station_id = s.station_id
                ORDER BY reported_at DESC LIMIT 1) r"""),
            "evenements": _one(conn, f"SELECT COUNT(*) FROM {v}.events"),
            "dates_a_venir": _one(conn, f"SELECT COUNT(*) FROM {v}.event_occurrences WHERE end_ts >= now()"),
            "parkings_velo": _one(conn, f"SELECT COUNT(*) FROM {v}.bike_parkings"),
        }})
    else:
        out.append({"source": "velo", "label": "Pipeline vélo (Pena)", "schema": VELO, "loaded": False, "figures": {}})
    c = f'"{COUNTERS}"'
    loaded = exists(conn, f"{c}.counters") and exists(conn, f"{c}.counts_hourly")
    out.append({"source": "compteurs", "label": "Fil rouge : compteurs vélo", "schema": COUNTERS, "loaded": loaded,
                "figures": {
                    "compteurs": _one(conn, f"SELECT COUNT(*) FROM {c}.counters"),
                    "heures_estimees": _estimate(conn, f"{COUNTERS}.counts_hourly"),
                    "derniere_heure": _one(conn, f"""SELECT MAX(h.ts) FROM {c}.counters k, LATERAL (
                        SELECT ts FROM {c}.counts_hourly WHERE counter_id = k.counter_id ORDER BY ts DESC LIMIT 1) h"""),
                } if loaded else {}})
    t = f'"{TRANSPORT}"'
    loaded = exists(conn, f"{t}.feeds")
    out.append({"source": "transport", "label": "Réseau Astuce (Axel)", "schema": TRANSPORT, "loaded": loaded,
                "figures": {
                    "version_gtfs": _one(conn, f"SELECT gtfs_version FROM {t}.feeds ORDER BY imported_at DESC LIMIT 1"),
                    "arrets_estimes": _estimate(conn, f"{TRANSPORT}.stops"),
                    "horaires_estimes": _estimate(conn, f"{TRANSPORT}.stop_times"),
                    "positions_temps_reel_estimees": _estimate(conn, "realtime.vehicle_positions"),
                } if loaded else {}})
    out.append({"source": "riveo", "label": "Riveo (API)", "schema": "riveo", "loaded": True, "figures": {
        "zones": _one(conn, "SELECT COUNT(*) FROM zones"),
        "stations_transport": _one(conn, "SELECT COUNT(*) FROM transit_stops"),
        "stations_astuce": _one(conn, "SELECT COUNT(*) FROM transit_stops WHERE stop_id LIKE 'astuce-%'"),
        "badges_actifs": _one(conn, "SELECT COUNT(*) FROM nfc_tags WHERE active"),
        "utilisateurs": _one(conn, "SELECT COUNT(*) FROM users"),
        "passages": _one(conn, "SELECT COUNT(*) FROM passages"),
    }})
    # "Loaded" means the pipeline has put data in, not only created its tables.
    key = {"velo": "stations_lovelo", "compteurs": "compteurs", "transport": "version_gtfs"}
    for src in out:
        if src["source"] in key:
            src["loaded"] = bool(src["figures"].get(key[src["source"]]))
    return out
