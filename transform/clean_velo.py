"""Nettoyage : fonctions pures, testables sans réseau ni base.

Chaque fonction renvoie (lignes_valides, rejets).
Un rejet = {"source", "record_id", "reason", "payload"}.
"""
from __future__ import annotations

import re
import unicodedata
from datetime import datetime, timezone

from etl import velo_config as C

Rows = list[dict]


def _reject(source: str, rid, reason: str, payload) -> dict:
    return {"source": source, "record_id": None if rid is None else str(rid), "reason": reason, "payload": payload}


def _in_bbox(lat, lon) -> bool:
    b = C.BBOX
    return lat is not None and lon is not None and b["lat_min"] <= lat <= b["lat_max"] and b["lon_min"] <= lon <= b["lon_max"]


def _to_float(v):
    try:
        f = float(str(v).replace(",", "."))
        return f if f == f else None  # NaN -> None
    except (TypeError, ValueError):
        return None


def _to_int(v):
    f = _to_float(v)
    return None if f is None else int(round(f))


def _to_bool(v):
    if v is None:
        return None
    if isinstance(v, bool):
        return v
    s = str(v).strip().lower()
    if s in {"true", "1", "oui", "yes", "vrai", "t"}:
        return True
    if s in {"false", "0", "non", "no", "faux", "f"}:
        return False
    return None


def _clean_text(v):
    if v is None:
        return None
    s = re.sub(r"\s+", " ", str(v)).strip()
    return s or None


# ------------------------------------------------------------------ Lovélo
def clean_stations(raw: list[dict]) -> tuple[Rows, Rows]:
    ok, rej, seen = [], [], set()
    for st in raw:
        sid = st.get("station_id")
        lat, lon = _to_float(st.get("lat")), _to_float(st.get("lon"))
        name = _clean_text(st.get("name"))
        if not sid:
            rej.append(_reject("lovelo_stations", None, "identifiant manquant", st)); continue
        if sid in seen:
            rej.append(_reject("lovelo_stations", sid, "doublon", st)); continue
        if not _in_bbox(lat, lon):
            rej.append(_reject("lovelo_stations", sid, "coordonnees hors Metropole", st)); continue
        cap = _to_int(st.get("capacity"))
        seen.add(sid)
        ok.append({
            "station_id": str(sid),
            "name": name or f"Station {sid}",
            "address": _clean_text(st.get("address")),
            "lat": lat, "lon": lon,
            "capacity": cap if cap is not None and cap >= 0 else None,
        })
    return ok, rej


def _electric_type_ids(vehicle_types: list[dict]) -> set[str]:
    return {vt["vehicle_type_id"] for vt in vehicle_types
            if str(vt.get("propulsion_type", "")).startswith("electric")}


def clean_status(raw: list[dict], known_stations: set[str], vehicle_types: list[dict] | None = None,
                 capacities: dict[str, int | None] | None = None) -> tuple[Rows, Rows]:
    ok, rej = [], []
    elec = _electric_type_ids(vehicle_types or [])
    capacities = capacities or {}
    for st in raw:
        sid = str(st.get("station_id")) if st.get("station_id") is not None else None
        if sid not in known_stations:
            rej.append(_reject("lovelo_status", sid, "station inconnue", st)); continue
        ts = st.get("last_reported")
        try:
            reported = datetime.fromtimestamp(int(ts), tz=timezone.utc)
        except (TypeError, ValueError, OSError):
            rej.append(_reject("lovelo_status", sid, "horodatage invalide", st)); continue
        bikes, docks = _to_int(st.get("num_bikes_available")), _to_int(st.get("num_docks_available"))
        if bikes is None or bikes < 0 or (docks is not None and docks < 0):
            rej.append(_reject("lovelo_status", sid, "compteur negatif ou manquant", st)); continue
        cap = capacities.get(sid)
        if cap and bikes > cap * 1.5:
            rej.append(_reject("lovelo_status", sid, "velos > capacite", st)); continue
        ebikes = _to_int(st.get("num_ebikes_available"))
        if ebikes is None and elec and st.get("vehicle_types_available"):
            ebikes = sum(_to_int(v.get("count")) or 0 for v in st["vehicle_types_available"]
                         if v.get("vehicle_type_id") in elec)
        ok.append({
            "station_id": sid, "reported_at": reported,
            "bikes_available": bikes, "ebikes_available": ebikes, "docks_available": docks,
            "is_renting": _to_bool(st.get("is_renting")), "is_returning": _to_bool(st.get("is_returning")),
        })
    return ok, rej


# --------------------------------------------------------- Stationnements
def _norm_col(c: str) -> str:
    c = unicodedata.normalize("NFKD", c).encode("ascii", "ignore").decode().lower().strip()
    return re.sub(r"[^a-z0-9]+", "_", c).strip("_")


def _parse_xy(v):
    """coordonneesxy : « [lon, lat] » selon le schéma ; tolère « lat,lon » et inverse si besoin."""
    nums = re.findall(r"-?\d+(?:\.\d+)?", str(v or ""))
    if len(nums) < 2:
        return None, None
    a, b = float(nums[0]), float(nums[1])
    lon, lat = (a, b) if abs(a) < abs(b) else (b, a)   # en Normandie |lon| ≈ 1 < |lat| ≈ 49
    return lat, lon


def clean_parkings(df) -> tuple[Rows, Rows]:
    df = df.rename(columns={c: _norm_col(c) for c in df.columns})
    ok, rej, seen = [], [], set()
    for i, r in enumerate(df.to_dict("records")):
        r = {k: (None if (isinstance(v, float) and v != v) else v) for k, v in r.items()}
        pid = r.get("id_local") or r.get("id_osm") or r.get("id") or f"ligne_{i + 2}"
        if "coordonneesxy" in r:
            lat, lon = _parse_xy(r.get("coordonneesxy"))
        else:
            lat, lon = _to_float(r.get("lat") or r.get("latitude")), _to_float(r.get("lon") or r.get("longitude"))
        if pid in seen:
            rej.append(_reject("bike_parkings", pid, "doublon", r)); continue
        if not _in_bbox(lat, lon):
            rej.append(_reject("bike_parkings", pid, "coordonnees hors Metropole", r)); continue
        cap = _to_int(r.get("capacite"))
        if cap is not None and (cap < 0 or cap > 2000):
            rej.append(_reject("bike_parkings", pid, "capacite aberrante", r)); continue
        seen.add(pid)
        upd = r.get("date_maj")
        try:
            upd = datetime.fromisoformat(str(upd)[:10]).date() if upd else None
        except ValueError:
            upd = None
        ok.append({
            "parking_id": str(pid), "city_insee": _clean_text(r.get("code_com")),
            "lat": lat, "lon": lon, "capacity": cap,
            "capacity_cargo": _to_int(r.get("capacite_cargo")),
            "furniture": _clean_text(r.get("mobilier")), "access": _clean_text(r.get("acces")),
            "is_free": _to_bool(r.get("gratuit")), "is_covered": _to_bool(r.get("couverture")),
            "is_secured": _to_bool(r.get("surveillance")), "updated_on": upd,
        })
    return ok, rej


# ------------------------------------------------------------- Événements
def _parse_ts(v):
    if not v:
        return None
    try:
        return datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except ValueError:
        return None


def _txt(v):
    if isinstance(v, dict):
        v = v.get("fr") or next(iter(v.values()), None)
    return _clean_text(v)


def clean_events(raw: list[dict]) -> tuple[Rows, Rows, Rows]:
    """Renvoie (events, occurrences, rejets)."""
    events, occs, rej, seen = [], [], [], set()
    for ev in raw:
        uid = ev.get("uid")
        title = _txt(ev.get("title"))
        loc = ev.get("location") or {}
        lat, lon = _to_float(loc.get("latitude")), _to_float(loc.get("longitude"))
        if uid is None:
            rej.append(_reject("events", None, "uid manquant", ev)); continue
        if uid in seen:
            rej.append(_reject("events", uid, "doublon", {"uid": uid})); continue
        if not title:
            rej.append(_reject("events", uid, "titre manquant", {"uid": uid})); continue
        if not _in_bbox(lat, lon):
            rej.append(_reject("events", uid, "lieu hors Metropole ou non geolocalise",
                               {"uid": uid, "title": title, "city": loc.get("city")})); continue
        ev_occ = []
        for t in ev.get("timings") or []:
            b, e = _parse_ts(t.get("begin")), _parse_ts(t.get("end"))
            if b and e and e >= b:
                ev_occ.append({"event_uid": int(uid), "begin_ts": b, "end_ts": e})
        if not ev_occ:
            rej.append(_reject("events", uid, "aucune date valide", {"uid": uid, "title": title})); continue
        kw = ev.get("keywords") or []
        if isinstance(kw, dict):
            kw = kw.get("fr", [])
        seen.add(uid)
        events.append({
            "event_uid": int(uid), "title": title,
            "keywords": [k.strip().lower() for k in kw if isinstance(k, str) and k.strip()] or None,
            "venue_name": _clean_text(loc.get("name")), "address": _clean_text(loc.get("address")),
            "city": _clean_text(loc.get("city")), "lat": lat, "lon": lon,
            "status": _to_int(ev.get("status")),
            "url": f"https://openagenda.com/fr/{C.OA_AGENDA_SLUG}/events/{ev.get('slug')}" if ev.get("slug") else None,
            "updated_at": _parse_ts(ev.get("updatedAt")),
        })
        occs.extend({o["begin_ts"]: o for o in ev_occ}.values())   # dédoublonne les créneaux identiques
    return events, occs, rej
