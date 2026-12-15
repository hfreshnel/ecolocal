"""Collecte des événements de l'agenda OpenAgenda de la Métropole Rouen Normandie.

Deux modes :
  1. API OpenAgenda v2 (recommandé) : nécessite OPENAGENDA_KEY dans .env
  2. Repli sans clé : jeu « evenements-publics-openagenda » sur public.opendatasoft.com,
     filtré dans un rayon autour de Rouen.

Sorties :
  data/raw/openagenda_events_<date>.json   (brut)
  data/processed/events.csv                (aplati, une ligne par événement)
"""
from __future__ import annotations

import argparse
import json
import logging
from datetime import date

import pandas as pd
import requests

import config as C

log = logging.getLogger("openagenda")
S = requests.Session()
S.headers["User-Agent"] = C.USER_AGENT


# ---------------------------------------------------------------- API v2 ---
def resolve_agenda_uid() -> str:
    if C.OPENAGENDA_AGENDA_UID:
        return C.OPENAGENDA_AGENDA_UID
    r = S.get(
        f"{C.OPENAGENDA_API}/agendas",
        params={"key": C.OPENAGENDA_KEY, "slug[]": C.OPENAGENDA_AGENDA_SLUG},
        timeout=C.HTTP_TIMEOUT,
    )
    r.raise_for_status()
    agendas = r.json().get("agendas", [])
    if not agendas:
        raise RuntimeError(
            f"Agenda '{C.OPENAGENDA_AGENDA_SLUG}' introuvable : renseigne OPENAGENDA_AGENDA_UID dans .env"
        )
    uid = str(agendas[0]["uid"])
    log.info("Agenda %s -> uid %s", C.OPENAGENDA_AGENDA_SLUG, uid)
    return uid


def fetch_api(include_passed: bool = False) -> list[dict]:
    uid = resolve_agenda_uid()
    params = {
        "key": C.OPENAGENDA_KEY,
        "size": 300,
        "detailed": 1,
        "monolingual": "fr",
        "relative[]": ["passed", "current", "upcoming"] if include_passed else ["current", "upcoming"],
    }
    events, after = [], None
    while True:
        p = dict(params)
        if after:
            p["after[]"] = after
        r = S.get(f"{C.OPENAGENDA_API}/agendas/{uid}/events", params=p, timeout=C.HTTP_TIMEOUT)
        r.raise_for_status()
        js = r.json()
        batch = js.get("events", [])
        events.extend(batch)
        log.info("  +%d événements (total %d / %s)", len(batch), len(events), js.get("total"))
        after = js.get("after")
        if not after or not batch:
            break
    return events


def flatten_api(ev: dict) -> dict:
    loc = ev.get("location") or {}
    first = ev.get("firstTiming") or {}
    last = ev.get("lastTiming") or {}
    kw = ev.get("keywords") or []
    if isinstance(kw, dict):
        kw = kw.get("fr", [])
    return {
        "uid": ev.get("uid"),
        "titre": ev.get("title"),
        "description": ev.get("description"),
        "mots_cles": "|".join(kw) if isinstance(kw, list) else kw,
        "debut": first.get("begin"),
        "fin": last.get("end"),
        "nb_creneaux": len(ev.get("timings") or []),
        "statut": ev.get("status"),
        "mode_participation": ev.get("attendanceMode"),
        "lieu": loc.get("name"),
        "adresse": loc.get("address"),
        "commune": loc.get("city"),
        "code_postal": loc.get("postalCode"),
        "insee": loc.get("insee"),
        "lat": loc.get("latitude"),
        "lon": loc.get("longitude"),
        "conditions": ev.get("conditions"),
        "url": f"https://openagenda.com/fr/{C.OPENAGENDA_AGENDA_SLUG}/events/{ev.get('slug')}",
        "source": "openagenda_api",
    }


# ------------------------------------------------------------- Repli ODS ---
def fetch_ods() -> list[dict]:
    where = (
        f"within_distance(location_coordinates, geom'POINT({C.ROUEN_LON} {C.ROUEN_LAT})', {C.RAYON_KM}km)"
        f" AND lastdate_end >= '{date.today().isoformat()}'"
    )
    r = S.get(C.ODS_OPENAGENDA_URL, params={"where": where}, timeout=C.HTTP_TIMEOUT * 3)
    r.raise_for_status()
    return r.json()


def flatten_ods(ev: dict) -> dict:
    coords = ev.get("location_coordinates") or {}
    kw = ev.get("keywords_fr")
    return {
        "uid": ev.get("uid"),
        "titre": ev.get("title_fr"),
        "description": ev.get("description_fr"),
        "mots_cles": "|".join(kw) if isinstance(kw, list) else kw,
        "debut": ev.get("firstdate_begin"),
        "fin": ev.get("lastdate_end"),
        "nb_creneaux": None,
        "statut": None,
        "mode_participation": None,
        "lieu": ev.get("location_name"),
        "adresse": ev.get("location_address"),
        "commune": ev.get("location_city"),
        "code_postal": ev.get("location_postalcode"),
        "insee": ev.get("location_insee"),
        "lat": coords.get("lat"),
        "lon": coords.get("lon"),
        "conditions": ev.get("conditions_fr"),
        "url": ev.get("canonicalurl"),
        "source": "opendatasoft",
    }


# ------------------------------------------------------------------ main ---
def run(include_passed: bool = False, force_ods: bool = False) -> pd.DataFrame:
    if C.OPENAGENDA_KEY and not force_ods:
        log.info("Mode API OpenAgenda v2")
        raw, flat = fetch_api(include_passed), flatten_api
    else:
        log.warning("Pas de OPENAGENDA_KEY : repli sur le jeu Opendatasoft (rayon %d km)", C.RAYON_KM)
        raw, flat = fetch_ods(), flatten_ods

    raw_path = C.DATA_RAW / f"openagenda_events_{date.today():%Y%m%d}.json"
    raw_path.write_text(json.dumps(raw, ensure_ascii=False, indent=1), encoding="utf-8")

    rows = [flat(e) for e in raw]
    if not rows:
        log.warning("Aucun événement récupéré.")
        rows = [dict.fromkeys(flat({}))]
    df = pd.DataFrame(rows).dropna(subset=["uid"]).drop_duplicates("uid")
    for col in ("debut", "fin"):
        df[col] = pd.to_datetime(df[col], errors="coerce", utc=True).dt.tz_convert("Europe/Paris")
    df["lat"] = pd.to_numeric(df["lat"], errors="coerce")
    df["lon"] = pd.to_numeric(df["lon"], errors="coerce")
    out = C.DATA_PROCESSED / "events.csv"
    df.to_csv(out, index=False, encoding="utf-8-sig")
    log.info("%d événements -> %s", len(df), out)
    return df


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    ap = argparse.ArgumentParser()
    ap.add_argument("--passes", action="store_true", help="inclure aussi les événements passés (API)")
    ap.add_argument("--ods", action="store_true", help="forcer le repli Opendatasoft")
    a = ap.parse_args()
    run(a.passes, a.ods)
