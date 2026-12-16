"""Orchestration du pipeline vélo.

    py -m etl.run_velo                      # tout : schéma, stations, état, stationnements, événements, liens
    py -m etl.run_velo --etape status       # un seul relevé de disponibilité Lovélo
    py -m etl.run_velo --boucle 5           # relevé Lovélo toutes les 5 min (Ctrl+C pour arrêter)
    py -m etl.run_velo --etape events --passes   # inclure les événements passés

Étapes : schema, stations, status, parkings, events, link, all
"""
from __future__ import annotations

import argparse
import logging
import sys
import time
from datetime import datetime, timezone

from chargement import load_velo as load
from collecte import lovelo_collector as extract
from etl import velo_config as C
from transform import clean_velo as clean

log = logging.getLogger("pipeline")


def _step(conn, name, fn):
    started = datetime.now(timezone.utc)
    try:
        n_in, n_ok, n_rej = fn()
        load.log_run(conn, name, started, n_in, n_ok, n_rej)
        conn.commit()
        log.info("[%s] %d lus, %d chargés, %d rejetés", name, n_in, n_ok, n_rej)
    except Exception as e:
        conn.rollback()
        load.log_run(conn, name, started, 0, 0, 0, "erreur", str(e)[:500])
        conn.commit()
        log.exception("[%s] échec", name)
        raise


def step_stations(conn, feeds):
    raw = extract.lovelo_station_information(feeds)
    ok, rej = clean.clean_stations(raw)
    load.upsert(conn, "lovelo_stations", ok, ["station_id"])
    load.save_rejects(conn, rej)
    return len(raw), len(ok), len(rej)


def step_status(conn, feeds):
    raw = extract.lovelo_station_status(feeds)
    vtypes = extract.lovelo_vehicle_types(feeds)
    caps = dict(conn.execute("SELECT station_id, capacity FROM lovelo_stations").fetchall())
    ok, rej = clean.clean_status(raw, set(caps), vtypes, caps)
    load.upsert(conn, "lovelo_status", ok, ["station_id", "reported_at"], update=False)
    load.save_rejects(conn, rej)
    return len(raw), len(ok), len(rej)


def step_parkings(conn):
    df = extract.bike_parkings_csv()
    ok, rej = clean.clean_parkings(df)
    load.upsert(conn, "bike_parkings", ok, ["parking_id"])
    load.save_rejects(conn, rej)
    return len(df), len(ok), len(rej)


def step_events(conn, passes=False):
    raw = extract.openagenda_events(passes)
    events, occs, rej = clean.clean_events(raw)
    load.upsert(conn, "events", events, ["event_uid"])
    uids = [e["event_uid"] for e in events]
    conn.execute("DELETE FROM event_occurrences WHERE event_uid = ANY(%s)", (uids,))  # dates à jour
    load.upsert(conn, "event_occurrences", occs, ["event_uid", "begin_ts"])
    load.save_rejects(conn, rej)
    return len(raw), len(events), len(rej)


def step_link(conn):
    n1, n2 = load.link_events(conn)
    log.info("Liens : %d événement-station Lovélo (≤ %d m), %d événement-stationnement (≤ %d m)",
             n1, C.RAYON_LOVELO_M, n2, C.RAYON_PARKING_M)
    return n1 + n2, n1 + n2, 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--etape", default="all",
                    choices=["schema", "stations", "status", "parkings", "events", "link", "all"])
    ap.add_argument("--passes", action="store_true", help="inclure les événements passés")
    ap.add_argument("--boucle", type=int, metavar="MIN", help="relevé Lovélo toutes les MIN minutes")
    a = ap.parse_args()

    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s",
        handlers=[logging.StreamHandler(sys.stdout),
                  logging.FileHandler(C.LOGS / f"pipeline_{datetime.now():%Y%m%d}.log", encoding="utf-8")],
    )

    with load.connect() as conn:
        load.init_schema(conn)
        if a.etape == "schema":
            return
        feeds = extract.gbfs_feeds() if a.etape in ("stations", "status", "all") or a.boucle else None

        if a.boucle:
            _step(conn, "stations", lambda: step_stations(conn, feeds))
            log.info("Relevés Lovélo toutes les %d min — Ctrl+C pour arrêter", a.boucle)
            try:
                while True:
                    _step(conn, "status", lambda: step_status(conn, feeds))
                    time.sleep(a.boucle * 60)
            except KeyboardInterrupt:
                log.info("Arrêt demandé.")
            return

        if a.etape in ("stations", "all"):
            _step(conn, "stations", lambda: step_stations(conn, feeds))
        if a.etape in ("status", "all"):
            _step(conn, "status", lambda: step_status(conn, feeds))
        if a.etape in ("parkings", "all"):
            _step(conn, "parkings", lambda: step_parkings(conn))
        if a.etape in ("events", "all"):
            _step(conn, "events", lambda: step_events(conn, a.passes))
        if a.etape in ("link", "all"):
            _step(conn, "link", lambda: step_link(conn))


if __name__ == "__main__":
    main()
