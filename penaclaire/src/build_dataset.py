"""Croise événements et réseau Astuce.

Pour chaque événement : arrêt le plus proche, distance, lignes et fréquence de desserte,
nombre d'arrêts à moins de 500 m, et un indicateur simple d'accessibilité en transport.

Sortie : data/processed/events_transport.csv
"""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd

import config as C

log = logging.getLogger("build")
R_TERRE_M = 6_371_000


def haversine_matrix(lat1, lon1, lat2, lon2) -> np.ndarray:
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    dlat = lat2[None, :] - lat1[:, None]
    dlon = lon2[None, :] - lon1[:, None]
    a = np.sin(dlat / 2) ** 2 + np.cos(lat1)[:, None] * np.cos(lat2)[None, :] * np.sin(dlon / 2) ** 2
    return 2 * R_TERRE_M * np.arcsin(np.sqrt(a))


def niveau_access(row) -> str:
    if pd.isna(row["dist_arret_m"]):
        return "inconnu"
    if row["dist_arret_m"] <= 300 and row["passages_jour_500m"] >= 200:
        return "très bonne"
    if row["dist_arret_m"] <= 500 and row["passages_jour_500m"] >= 50:
        return "bonne"
    if row["dist_arret_m"] <= 800:
        return "moyenne"
    return "faible"


def run() -> pd.DataFrame:
    ev = pd.read_csv(C.DATA_PROCESSED / "events.csv")
    stops = pd.read_csv(C.DATA_PROCESSED / "stops.csv").dropna(subset=["stop_lat", "stop_lon"])

    geo = ev.dropna(subset=["lat", "lon"])
    cols = ["arret_proche", "dist_arret_m", "lignes_arret", "modes_arret",
            "nb_arrets_500m", "passages_jour_500m", "passages_soir_500m"]
    res = pd.DataFrame(index=geo.index, columns=cols)

    s_lat, s_lon = stops["stop_lat"].to_numpy(), stops["stop_lon"].to_numpy()
    for start in range(0, len(geo), 500):  # par paquets pour limiter la mémoire
        chunk = geo.iloc[start:start + 500]
        d = haversine_matrix(chunk["lat"].to_numpy(), chunk["lon"].to_numpy(), s_lat, s_lon)
        idx = d.argmin(axis=1)
        near = d <= 500
        res.loc[chunk.index, "arret_proche"] = stops["stop_name"].to_numpy()[idx]
        res.loc[chunk.index, "dist_arret_m"] = d[np.arange(len(chunk)), idx].round()
        res.loc[chunk.index, "lignes_arret"] = stops["lignes"].to_numpy()[idx]
        res.loc[chunk.index, "modes_arret"] = stops["modes"].to_numpy()[idx]
        res.loc[chunk.index, "nb_arrets_500m"] = near.sum(axis=1)
        res.loc[chunk.index, "passages_jour_500m"] = near @ stops["passages_jour"].to_numpy()
        res.loc[chunk.index, "passages_soir_500m"] = near @ stops["passages_soir_19_24h"].to_numpy()

    out = ev.join(res)
    for c in ("dist_arret_m", "nb_arrets_500m", "passages_jour_500m", "passages_soir_500m"):
        out[c] = pd.to_numeric(out[c], errors="coerce")
    out["accessibilite_tc"] = out.apply(niveau_access, axis=1)

    p = C.DATA_PROCESSED / "events_transport.csv"
    out.to_csv(p, index=False, encoding="utf-8-sig")
    log.info("%d événements enrichis -> %s", len(out), p)
    log.info("Accessibilité TC :\n%s", out["accessibilite_tc"].value_counts().to_string())
    log.info("Top communes :\n%s", out["commune"].value_counts().head(10).to_string())
    return out


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    run()
