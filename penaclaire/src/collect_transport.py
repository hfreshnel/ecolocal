"""Collecte des données bus / métro / TEOR du réseau Astuce (Métropole Rouen Normandie).

1. GTFS statique (arrêts, lignes, horaires) -> data/raw/gtfs_astuce/
   puis tables utiles dans data/processed/ :
     - routes.csv          lignes (métro, tram/TEOR, bus, ferry…)
     - stops.csv           arrêts géolocalisés
     - stop_routes.csv     quelles lignes desservent quel arrêt
     - stop_frequency.csv  nombre de passages par arrêt un jour de semaine type
2. (optionnel) instantané temps réel des positions de véhicules -> data/raw/rt/
"""
from __future__ import annotations

import argparse
import io
import json
import logging
import zipfile
from datetime import datetime

import pandas as pd
import requests

import config as C

log = logging.getLogger("transport")
S = requests.Session()
S.headers["User-Agent"] = C.USER_AGENT

GTFS_DIR = C.DATA_RAW / "gtfs_astuce"
ROUTE_TYPES = {0: "Tram / TEOR", 1: "Métro", 2: "Train", 3: "Bus", 4: "Ferry (bac)",
               5: "Câble", 6: "Téléphérique", 7: "Funiculaire", 11: "Trolleybus", 12: "Monorail"}


def download_gtfs() -> None:
    log.info("Téléchargement GTFS Astuce…")
    r = S.get(C.GTFS_ASTUCE_URL, timeout=C.HTTP_TIMEOUT * 3)
    r.raise_for_status()
    GTFS_DIR.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        z.extractall(GTFS_DIR)
        log.info("  %d fichiers extraits : %s", len(z.namelist()), ", ".join(z.namelist()))


def _read(name: str, **kw) -> pd.DataFrame:
    return pd.read_csv(GTFS_DIR / f"{name}.txt", dtype=str, encoding="utf-8-sig", **kw)


def _typical_weekday_services(cal: pd.DataFrame | None, cal_dates: pd.DataFrame | None) -> set[str]:
    """Services actifs le prochain mardi (jour de semaine représentatif)."""
    today = pd.Timestamp.today().normalize()
    target = today + pd.Timedelta(days=(1 - today.weekday()) % 7 or 7)
    ds = target.strftime("%Y%m%d")
    active: set[str] = set()
    if cal is not None and not cal.empty:
        m = (cal["tuesday"] == "1") & (cal["start_date"] <= ds) & (cal["end_date"] >= ds)
        active |= set(cal.loc[m, "service_id"])
    if cal_dates is not None and not cal_dates.empty:
        d = cal_dates[cal_dates["date"] == ds]
        active |= set(d.loc[d["exception_type"] == "1", "service_id"])
        active -= set(d.loc[d["exception_type"] == "2", "service_id"])
    log.info("Jour type retenu : %s (%d services actifs)", target.date(), len(active))
    return active


def build_tables() -> dict[str, pd.DataFrame]:
    routes = _read("routes")
    routes["route_type"] = pd.to_numeric(routes["route_type"], errors="coerce")
    routes["mode"] = routes["route_type"].map(ROUTE_TYPES).fillna("Autre")

    stops = _read("stops")
    stops["stop_lat"] = pd.to_numeric(stops["stop_lat"], errors="coerce")
    stops["stop_lon"] = pd.to_numeric(stops["stop_lon"], errors="coerce")
    if "location_type" in stops:
        stops = stops[stops["location_type"].fillna("0").isin(["0", ""])]  # points d'arrêt physiques

    trips = _read("trips", usecols=["route_id", "service_id", "trip_id"])
    st = _read("stop_times", usecols=["trip_id", "stop_id", "departure_time"])

    # Lignes desservant chaque arrêt
    st_tr = st.merge(trips, on="trip_id").merge(routes[["route_id", "route_short_name", "mode"]], on="route_id")
    stop_routes = (st_tr[["stop_id", "route_id", "route_short_name", "mode"]]
                   .drop_duplicates().sort_values(["stop_id", "route_short_name"]))

    # Fréquence de passage un jour de semaine type
    cal = _read("calendar") if (GTFS_DIR / "calendar.txt").exists() else None
    cal_d = _read("calendar_dates") if (GTFS_DIR / "calendar_dates.txt").exists() else None
    services = _typical_weekday_services(cal, cal_d)
    day = st_tr[st_tr["service_id"].isin(services)].copy()
    day["heure"] = pd.to_numeric(day["departure_time"].str.slice(0, 2), errors="coerce")
    freq = day.groupby("stop_id").agg(
        passages_jour=("trip_id", "size"),
        passages_soir_19_24h=("heure", lambda h: int(((h >= 19) & (h < 24)).sum())),
        nb_lignes=("route_id", "nunique"),
        lignes=("route_short_name", lambda s: "|".join(sorted(set(s.dropna())))),
        modes=("mode", lambda s: "|".join(sorted(set(s)))),
    ).reset_index()

    stops_out = stops[["stop_id", "stop_name", "stop_lat", "stop_lon"]
                      + [c for c in ("parent_station",) if c in stops]].merge(freq, on="stop_id", how="left")
    stops_out[["passages_jour", "passages_soir_19_24h", "nb_lignes"]] = (
        stops_out[["passages_jour", "passages_soir_19_24h", "nb_lignes"]].fillna(0).astype(int))

    tables = {
        "routes": routes[[c for c in ("route_id", "agency_id", "route_short_name", "route_long_name",
                                      "route_type", "mode", "route_color") if c in routes]],
        "stops": stops_out,
        "stop_routes": stop_routes,
    }
    for name, df in tables.items():
        p = C.DATA_PROCESSED / f"{name}.csv"
        df.to_csv(p, index=False, encoding="utf-8-sig")
        log.info("%-12s %6d lignes -> %s", name, len(df), p)
    log.info("Répartition des lignes par mode :\n%s", routes["mode"].value_counts().to_string())
    return tables


def snapshot_realtime() -> None:
    """Enregistre un instantané des positions de véhicules (métro, TEOR, bus Transdev)."""
    r = S.get(C.GTFS_RT_POSITIONS_JSON, timeout=C.HTTP_TIMEOUT)
    r.raise_for_status()
    rt_dir = C.DATA_RAW / "rt"
    rt_dir.mkdir(exist_ok=True)
    p = rt_dir / f"vehicle_positions_{datetime.now():%Y%m%d_%H%M%S}.json"
    p.write_text(json.dumps(r.json(), ensure_ascii=False), encoding="utf-8")
    log.info("Instantané temps réel -> %s", p)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-download", action="store_true", help="réutiliser le GTFS déjà extrait")
    ap.add_argument("--temps-reel", action="store_true", help="prendre aussi un instantané temps réel")
    a = ap.parse_args()
    if not a.skip_download:
        download_gtfs()
    build_tables()
    if a.temps_reel:
        snapshot_realtime()
