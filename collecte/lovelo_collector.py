"""Extraction : Lovélo (GBFS), stationnements cyclables (CSV), événements (OpenAgenda).

Chaque fonction enregistre la réponse brute dans data/raw/ (traçabilité) puis la renvoie.
"""
from __future__ import annotations

import io
import json
import logging
from datetime import datetime

import pandas as pd
import requests

from etl import velo_config as C

log = logging.getLogger("extract")
S = requests.Session()
S.headers.update(C.HEADERS)


def _save_raw(name: str, content: str | bytes, ext: str) -> None:
    p = C.DATA_RAW / f"{name}_{datetime.now():%Y%m%d_%H%M%S}.{ext}"
    if isinstance(content, bytes):
        p.write_bytes(content)
    else:
        p.write_text(content, encoding="utf-8")


# ------------------------------------------------------------------ Lovélo
def gbfs_feeds() -> dict[str, str]:
    """Lit gbfs.json et renvoie {nom_du_flux: url}."""
    r = S.get(C.LOVELO_GBFS_URL, timeout=C.HTTP_TIMEOUT)
    r.raise_for_status()
    data = r.json()["data"]
    lang = "fr" if "fr" in data else next(iter(data))
    feeds = {f["name"]: f["url"] for f in data[lang]["feeds"]}
    log.info("Flux GBFS disponibles : %s", ", ".join(sorted(feeds)))
    return feeds


def _gbfs_get(url: str, name: str) -> dict:
    r = S.get(url, timeout=C.HTTP_TIMEOUT)
    r.raise_for_status()
    _save_raw(f"lovelo_{name}", r.text, "json")
    return r.json()


def lovelo_station_information(feeds: dict[str, str] | None = None) -> list[dict]:
    feeds = feeds or gbfs_feeds()
    return _gbfs_get(feeds["station_information"], "station_information")["data"]["stations"]


def lovelo_station_status(feeds: dict[str, str] | None = None) -> list[dict]:
    feeds = feeds or gbfs_feeds()
    js = _gbfs_get(feeds["station_status"], "station_status")
    return js["data"]["stations"]


def lovelo_vehicle_types(feeds: dict[str, str] | None = None) -> list[dict]:
    feeds = feeds or gbfs_feeds()
    if "vehicle_types" not in feeds:
        return []
    return _gbfs_get(feeds["vehicle_types"], "vehicle_types")["data"].get("vehicle_types", [])


# --------------------------------------------------------- Stationnements
def bike_parkings_csv() -> pd.DataFrame:
    r = S.get(C.PARKINGS_URL, timeout=C.HTTP_TIMEOUT)
    r.raise_for_status()
    _save_raw("stationnements_cyclables", r.content, "csv")
    # séparateur détecté automatiquement (« , » ou « ; » selon les exports)
    df = pd.read_csv(io.BytesIO(r.content), sep=None, engine="python", dtype=str, encoding="utf-8-sig")
    log.info("Stationnements : %d lignes, colonnes = %s", len(df), list(df.columns))
    return df


# ------------------------------------------------------------- Événements
def _oa_get(path: str, params: dict) -> dict:
    r = S.get(f"{C.OA_API}{path}", params={"key": C.OA_KEY, **params}, timeout=C.HTTP_TIMEOUT)
    r.raise_for_status()
    return r.json()


def openagenda_events(include_passed: bool = False) -> list[dict]:
    if not C.OA_KEY:
        raise RuntimeError("OA_KEY manquante dans .env (clé publique OpenAgenda)")
    uid = C.OA_AGENDA_UID
    if not uid:
        agendas = _oa_get("/agendas", {"slug[]": C.OA_AGENDA_SLUG}).get("agendas", [])
        if not agendas:
            raise RuntimeError(f"Agenda {C.OA_AGENDA_SLUG} introuvable : renseigner OA_AGENDA_UID")
        uid = agendas[0]["uid"]
    rel = ["passed", "current", "upcoming"] if include_passed else ["current", "upcoming"]
    events, after = [], None
    while True:
        params = {"size": 300, "detailed": 1, "monolingual": "fr", "relative[]": rel}
        if after:
            params["after[]"] = after
        js = _oa_get(f"/agendas/{uid}/events", params)
        batch = js.get("events", [])
        events.extend(batch)
        log.info("OpenAgenda : +%d (total %d / %s)", len(batch), len(events), js.get("total"))
        after = js.get("after")
        if not after or not batch:
            break
    _save_raw("openagenda_events", json.dumps(events, ensure_ascii=False), "json")
    return events
