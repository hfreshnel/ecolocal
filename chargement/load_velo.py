"""Chargement PostgreSQL : création du schéma, upserts idempotents, rejets, journal des exécutions."""
from __future__ import annotations

import json
import logging
from contextlib import contextmanager
from datetime import datetime, timezone

import psycopg
from psycopg.types.json import Jsonb

from etl import velo_config as C

log = logging.getLogger("load")


@contextmanager
def connect():
    with psycopg.connect(C.PG_DSN) as conn:
        yield conn


def init_schema(conn) -> None:
    for name in C.SQL_FILES:          # surtout pas sql/*.sql : fr_01_schema.sql supprime les tables du groupe
        f = C.SQL_DIR / name
        conn.execute(f.read_text(encoding="utf-8"))
        log.info("SQL exécuté : %s", f.name)
    conn.commit()


def upsert(conn, table: str, rows: list[dict], key: list[str], update: bool = True) -> int:
    """INSERT ... ON CONFLICT : rejouer le pipeline ne crée jamais de doublon."""
    if not rows:
        return 0
    cols = list(rows[0].keys())
    placeholders = ", ".join(f"%({c})s" for c in cols)
    upd_cols = [c for c in cols if c not in key]
    if update and upd_cols:
        extra = ", updated_at = now()" if table == "lovelo_stations" else ""
        conflict = f"DO UPDATE SET {', '.join(f'{c} = EXCLUDED.{c}' for c in upd_cols)}{extra}"
    else:
        conflict = "DO NOTHING"
    sql = (f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({placeholders}) "
           f"ON CONFLICT ({', '.join(key)}) {conflict}")
    with conn.cursor() as cur:
        cur.executemany(sql, rows)
    return len(rows)


def _json_default(o):
    return o.isoformat() if hasattr(o, "isoformat") else str(o)


def save_rejects(conn, rejects: list[dict]) -> int:
    if not rejects:
        return 0
    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO rejects (source, record_id, reason, payload) VALUES (%s, %s, %s, %s)",
            [(r["source"], r["record_id"], r["reason"],
              Jsonb(json.loads(json.dumps(r["payload"], default=_json_default)))) for r in rejects],
        )
    return len(rejects)


def log_run(conn, step: str, started: datetime, rows_in: int, loaded: int, rejected: int,
            status: str = "ok", message: str | None = None) -> None:
    conn.execute(
        "INSERT INTO pipeline_runs (step, started_at, ended_at, rows_in, rows_loaded, rows_rejected, status, message)"
        " VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
        (step, started, datetime.now(timezone.utc), rows_in, loaded, rejected, status, message),
    )


def link_events(conn) -> tuple[int, int]:
    """Recalcule les liens événement ↔ stations Lovélo et événement ↔ stationnements."""
    with conn.cursor() as cur:
        cur.execute("TRUNCATE event_lovelo, event_parkings")
        cur.execute("""
            INSERT INTO event_lovelo (event_uid, station_id, distance_m)
            SELECT e.event_uid, s.station_id, distance_m(e.lat, e.lon, s.lat, s.lon)
            FROM events e CROSS JOIN lovelo_stations s
            WHERE e.lat IS NOT NULL AND distance_m(e.lat, e.lon, s.lat, s.lon) <= %s
        """, (C.RAYON_LOVELO_M,))
        n1 = cur.rowcount
        cur.execute("""
            INSERT INTO event_parkings (event_uid, parking_id, distance_m)
            SELECT e.event_uid, p.parking_id, distance_m(e.lat, e.lon, p.lat, p.lon)
            FROM events e CROSS JOIN bike_parkings p
            WHERE e.lat IS NOT NULL AND distance_m(e.lat, e.lon, p.lat, p.lon) <= %s
        """, (C.RAYON_PARKING_M,))
        n2 = cur.rowcount
    return n1, n2
