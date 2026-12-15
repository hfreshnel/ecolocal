"""ECOLOCAL — Collecte des données de transport du réseau Astuce (Métropole Rouen Normandie).

Sources (transport.data.gouv.fr, jeu « Réseau urbain Astuce ») :
  - GTFS statique : arrêts, lignes (métro, TEOR, bus, bac), horaires ;
  - GTFS-RT Transdev Rouen (JSON, bus-tracker.fr) : positions des véhicules en temps réel.

Sorties (dossier data/astuce/ à la racine du dépôt, ignoré par Git) :
  gtfs/                    GTFS brut extrait
  routes.csv               lignes du réseau et leur mode
  stops.csv                arrêts géolocalisés + passages un jour de semaine type
                           (journée et soirée 19h-24h), nombre de lignes, lignes, modes
  stop_routes.csv          table arrêt <-> ligne
  rt/vehicle_positions_<horodatage>.json   instantané temps réel (option --temps-reel)

Dépendances : requests, pandas (déjà dans requirements.txt). Aucune clé nécessaire.

    python -m collecte.transport                 # télécharge le GTFS et construit les tables
    python -m collecte.transport --skip-download # reconstruit les tables depuis le GTFS déjà extrait
    python -m collecte.transport --temps-reel    # ajoute un instantané des positions de véhicules
"""
from __future__ import annotations

import argparse
import io
import json
import logging
import os
import zipfile
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests

log = logging.getLogger("transport")

ROOT = Path(__file__).resolve().parents[1]                      # racine du dépôt
OUT = Path(os.getenv("ASTUCE_DIR", ROOT / "data" / "astuce"))
GTFS_DIR = OUT / "gtfs"

GTFS_URL = os.getenv(
    "ASTUCE_GTFS_URL",
    "https://api.mrn.cityway.fr/dataflow/offre-tc/download?provider=ASTUCE&dataFormat=gtfs&dataProfil=ASTUCE",
)
RT_POSITIONS_URL = os.getenv(
    "ASTUCE_RT_URL",
    "https://gtfs.bus-tracker.fr/gtfs-rt/tcar/vehicle-positions.json",
)
TIMEOUT = 120
HEADERS = {"User-Agent": "ECOLOCAL (projet etudiant M1 IA & Data Ynov Rouen)"}

ROUTE_TYPES = {0: "Tram / TEOR", 1: "Métro", 2: "Train", 3: "Bus", 4: "Ferry (bac)",
               5: "Câble", 6: "Téléphérique", 7: "Funiculaire", 11: "Trolleybus", 12: "Monorail"}


def download_gtfs() -> None:
    log.info("Téléchargement du GTFS Astuce…")
    r = requests.get(GTFS_URL, headers=HEADERS, timeout=TIMEOUT)
    r.raise_for_status()
    GTFS_DIR.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        z.extractall(GTFS_DIR)
        log.info("%d fichiers extraits : %s", len(z.namelist()), ", ".join(z.namelist()))


def _read(name: str, **kw) -> pd.DataFrame:
    return pd.read_csv(GTFS_DIR / f"{name}.txt", dtype=str, encoding="utf-8-sig", **kw)


def _read_optional(name: str) -> pd.DataFrame | None:
    return _read(name) if (GTFS_DIR / f"{name}.txt").exists() else None


def services_jour_type(cal: pd.DataFrame | None, cal_dates: pd.DataFrame | None) -> set[str]:
    """Services actifs le prochain mardi (jour de semaine représentatif)."""
    today = pd.Timestamp.today().normalize()
    target = today + pd.Timedelta(days=(1 - today.weekday()) % 7 or 7)
    ds = target.strftime("%Y%m%d")
    actifs: set[str] = set()
    if cal is not None and not cal.empty:
        m = (cal["tuesday"] == "1") & (cal["start_date"] <= ds) & (cal["end_date"] >= ds)
        actifs |= set(cal.loc[m, "service_id"])
    if cal_dates is not None and not cal_dates.empty:
        d = cal_dates[cal_dates["date"] == ds]
        actifs |= set(d.loc[d["exception_type"] == "1", "service_id"])
        actifs -= set(d.loc[d["exception_type"] == "2", "service_id"])
    log.info("Jour type retenu : %s (%d services actifs)", target.date(), len(actifs))
    return actifs


def build_tables() -> dict[str, pd.DataFrame]:
    routes = _read("routes")
    routes["route_type"] = pd.to_numeric(routes["route_type"], errors="coerce")
    routes["mode"] = routes["route_type"].map(ROUTE_TYPES).fillna("Autre")

    stops = _read("stops")
    stops["stop_lat"] = pd.to_numeric(stops["stop_lat"], errors="coerce")
    stops["stop_lon"] = pd.to_numeric(stops["stop_lon"], errors="coerce")
    if "location_type" in stops:
        stops = stops[stops["location_type"].fillna("0").isin(["0", ""])]   # points d'arrêt physiques

    trips = _read("trips", usecols=["route_id", "service_id", "trip_id"])
    st = _read("stop_times", usecols=["trip_id", "stop_id", "departure_time"])
    st = st.merge(trips, on="trip_id").merge(
        routes[["route_id", "route_short_name", "mode"]], on="route_id")

    stop_routes = (st[["stop_id", "route_id", "route_short_name", "mode"]]
                   .drop_duplicates().sort_values(["stop_id", "route_short_name"]))

    services = services_jour_type(_read_optional("calendar"), _read_optional("calendar_dates"))
    jour = st[st["service_id"].isin(services)].copy()
    jour["heure"] = pd.to_numeric(jour["departure_time"].str.slice(0, 2), errors="coerce")
    freq = jour.groupby("stop_id").agg(
        passages_jour=("trip_id", "size"),
        passages_soir_19_24h=("heure", lambda h: int(((h >= 19) & (h < 24)).sum())),
        nb_lignes=("route_id", "nunique"),
        lignes=("route_short_name", lambda s: "|".join(sorted(set(s.dropna())))),
        modes=("mode", lambda s: "|".join(sorted(set(s)))),
    ).reset_index()

    cols = ["stop_id", "stop_name", "stop_lat", "stop_lon"] + [c for c in ("parent_station",) if c in stops]
    stops_out = stops[cols].merge(freq, on="stop_id", how="left")
    num = ["passages_jour", "passages_soir_19_24h", "nb_lignes"]
    stops_out[num] = stops_out[num].fillna(0).astype(int)

    tables = {
        "routes": routes[[c for c in ("route_id", "agency_id", "route_short_name", "route_long_name",
                                      "route_type", "mode", "route_color") if c in routes]],
        "stops": stops_out,
        "stop_routes": stop_routes,
    }
    OUT.mkdir(parents=True, exist_ok=True)
    for name, df in tables.items():
        p = OUT / f"{name}.csv"
        df.to_csv(p, index=False, encoding="utf-8-sig")
        log.info("%-12s %6d lignes -> %s", name, len(df), p)
    log.info("Lignes par mode :\n%s", routes["mode"].value_counts().to_string())
    return tables


def snapshot_temps_reel() -> Path:
    """Enregistre un instantané des positions de véhicules (métro, TEOR, bus Transdev Rouen)."""
    r = requests.get(RT_POSITIONS_URL, headers=HEADERS, timeout=TIMEOUT)
    r.raise_for_status()
    rt_dir = OUT / "rt"
    rt_dir.mkdir(parents=True, exist_ok=True)
    p = rt_dir / f"vehicle_positions_{datetime.now():%Y%m%d_%H%M%S}.json"
    p.write_text(json.dumps(r.json(), ensure_ascii=False), encoding="utf-8")
    log.info("Instantané temps réel -> %s", p)
    return p


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    ap = argparse.ArgumentParser(description="Collecte GTFS / temps réel du réseau Astuce")
    ap.add_argument("--skip-download", action="store_true", help="réutiliser le GTFS déjà extrait")
    ap.add_argument("--temps-reel", action="store_true", help="prendre aussi un instantané temps réel")
    a = ap.parse_args()
    if not a.skip_download:
        download_gtfs()
    build_tables()
    if a.temps_reel:
        snapshot_temps_reel()


if __name__ == "__main__":
    main()
