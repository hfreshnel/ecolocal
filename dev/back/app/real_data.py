"""Reads the real open-data files collected by the data pipeline (Pena, 2026-12-15).

    lovelo_station_information_*.json   GBFS 2.3, Lovélo stations
    lovelo_station_status_*.json        GBFS 2.3, one snapshot of the stations
    openagenda_events_*.json            OpenAgenda export, events of the Métropole
    stationnements_cyclables_*.csv      public bike parkings of the Métropole

Only stations, events and parkings are real. The Lovélo history (4 weeks of readings) stays simulated
from the real snapshot: one snapshot cannot give the 4-week reference the affluence needs (D10, D29).
"""
import csv
import glob
import json
import os
from datetime import date, datetime

# OpenAgenda event status: 1 scheduled, 2 rescheduled, 3 moved online, 4 postponed, 5 full, 6 cancelled.
OA_CANCELLED = 6
OA_ONLINE_ONLY = 2  # attendanceMode: 1 offline, 2 online, 3 mixed
LONG_OCCURRENCE_H = 6  # longer timings are exhibitions or all-day slots, not a crowd at one moment


def _latest(folder: str, pattern: str) -> str:
    files = sorted(glob.glob(os.path.join(folder, pattern)))
    if not files:
        raise FileNotFoundError(f"{pattern} introuvable dans {folder}")
    return files[-1]


def _text(value) -> str | None:
    if isinstance(value, dict):  # multilingual fields
        value = value.get("fr") or next(iter(value.values()), None)
    return value.strip() if isinstance(value, str) and value.strip() else None


def load_stations(folder: str) -> list[dict]:
    info = json.load(open(_latest(folder, "lovelo_station_information_*.json"), encoding="utf-8"))
    status = json.load(open(_latest(folder, "lovelo_station_status_*.json"), encoding="utf-8"))
    snap = {s["station_id"]: s for s in status["data"]["stations"]}
    out = []
    for s in info["data"]["stations"]:
        st = snap.get(s["station_id"], {})
        out.append({"station_id": s["station_id"], "name": s["name"], "address": s.get("address"),
                    "lat": s["lat"], "lon": s["lon"], "capacity": s.get("capacity") or 0,
                    "bikes": st.get("num_bikes_available")})
    return out


def load_events(folder: str) -> list[dict]:
    raw = json.load(open(_latest(folder, "openagenda_events_*.json"), encoding="utf-8"))
    out = []
    for e in raw:
        if e.get("attendanceMode") == OA_ONLINE_ONLY:
            continue
        loc = e.get("location") or {}
        occ = []
        for t in e.get("timings") or []:
            b, en = datetime.fromisoformat(t["begin"]), datetime.fromisoformat(t["end"])
            if en >= b:
                occ.append((b, en))
        keywords = e.get("keywords")
        if isinstance(keywords, dict):
            keywords = keywords.get("fr")
        out.append({"event_uid": int(e["uid"]), "title": _text(e.get("title")) or "Événement",
                    "keywords": keywords or None, "venue_name": _text(loc.get("name")),
                    "address": _text(loc.get("address")), "city": _text(loc.get("city")),
                    "lat": loc.get("latitude"), "lon": loc.get("longitude"), "status": e.get("status"),
                    "url": e.get("canonicalUrl"),
                    "updated_at": datetime.fromisoformat(e["updatedAt"].replace("Z", "+00:00")) if e.get("updatedAt") else None,
                    "occurrences": occ})
    return out


def load_parkings(folder: str) -> list[tuple]:
    rows = []
    with open(_latest(folder, "stationnements_cyclables_*.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter=";"):
            lon, lat = json.loads(r["coordonneesxy"])
            rows.append((r['id_local'] or r['id_osm'], r["code_com"] or None, lat, lon, int(r["capacite"] or 0),
                         int(r["capacite_cargo"] or 0), (r["mobilier"] or "").lower() or None,
                         (r["acces"] or "").lower() or None, r["gratuit"] == "VRAI", None, None,
                         date.fromisoformat(r["date_maj"]) if r["date_maj"] else None))
    return rows
