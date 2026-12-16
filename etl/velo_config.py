"""Configuration du pipeline vélo (lue dans .env à la racine du dépôt).

Base PostgreSQL SÉPARÉE de celle du fil rouge (metropole) : ses tables events / event_occurrences
n'ont pas la même structure. Variable dédiée VELO_PG_DSN (PG_DSN reste celle du groupe).
"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

DATA_RAW = ROOT / "data" / "raw"
LOGS = ROOT / "logs"
SQL_DIR = ROOT / "sql"
SQL_FILES = ["velo_01_schema.sql", "velo_02_vues.sql"]   # uniquement les scripts du pipeline vélo
for d in (DATA_RAW, LOGS):
    d.mkdir(parents=True, exist_ok=True)

PG_DSN = os.getenv("VELO_PG_DSN", "postgresql://velo:velo@localhost:5433/velo")

# Lovélo — flux GBFS 2.3 publié par la Métropole (transport.data.gouv.fr)
LOVELO_GBFS_URL = os.getenv("LOVELO_GBFS_URL", "https://gbfs.urbansharing.com/lovelolibreservice.fr/gbfs.json")

# Stationnements cyclables de la Métropole (CSV, schéma national stationnement cyclable)
PARKINGS_URL = os.getenv(
    "PARKINGS_URL", "https://www.data.gouv.fr/api/1/datasets/r/83e8c429-d9ab-4aec-aa9d-6e7ca91420a3"
)

# OpenAgenda — agenda de la Métropole
OA_API = os.getenv("OA_API", "https://api.openagenda.com/v2")
OA_KEY = os.getenv("OA_KEY") or os.getenv("OPENAGENDA_KEY", "")
OA_AGENDA_SLUG = os.getenv("OA_AGENDA_SLUG", "rouen-normandie-metropole")
OA_AGENDA_UID = os.getenv("OA_AGENDA_UID", "")

# Emprise de la Métropole Rouen Normandie (contrôle de cohérence des coordonnées)
BBOX = {"lat_min": 49.20, "lat_max": 49.60, "lon_min": 0.75, "lon_max": 1.35}

# Rayons de rattachement aux événements (mètres)
RAYON_LOVELO_M = int(os.getenv("RAYON_LOVELO_M", "500"))
RAYON_PARKING_M = int(os.getenv("RAYON_PARKING_M", "300"))

HTTP_TIMEOUT = 60
HEADERS = {"User-Agent": "pipeline_velo (projet etudiant M1 IA & Data Ynov Rouen)"}
