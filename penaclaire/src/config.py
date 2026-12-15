"""Configuration centrale du projet EcoLocal."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_RAW = ROOT / "data" / "raw"
DATA_PROCESSED = ROOT / "data" / "processed"
LOGS = ROOT / "logs"
for _d in (DATA_RAW, DATA_PROCESSED, LOGS):
    _d.mkdir(parents=True, exist_ok=True)


def _load_dotenv() -> None:
    """Lit le fichier .env à la racine (sans dépendance externe)."""
    env_file = ROOT / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv()

# --- OpenAgenda ------------------------------------------------------------
OPENAGENDA_API = "https://api.openagenda.com/v2"
OPENAGENDA_KEY = os.getenv("OPENAGENDA_KEY", "")          # clé publique de lecture
OPENAGENDA_AGENDA_SLUG = os.getenv("OPENAGENDA_AGENDA_SLUG", "rouen-normandie-metropole")
OPENAGENDA_AGENDA_UID = os.getenv("OPENAGENDA_AGENDA_UID", "")  # optionnel, sinon résolu via le slug

# Repli sans clé : jeu national OpenAgenda republié sur Opendatasoft
ODS_OPENAGENDA_URL = (
    "https://public.opendatasoft.com/api/explore/v2.1/catalog/datasets/"
    "evenements-publics-openagenda/exports/json"
)

# Centre de Rouen + rayon couvrant la Métropole (71 communes)
ROUEN_LAT, ROUEN_LON = 49.4431, 1.0993
RAYON_KM = int(os.getenv("RAYON_KM", "25"))

# --- Transport (réseau Astuce) ----------------------------------------------
# Source : transport.data.gouv.fr, jeu « Réseau urbain Astuce » (ressource 64973)
GTFS_ASTUCE_URL = os.getenv(
    "GTFS_ASTUCE_URL",
    "https://api.mrn.cityway.fr/dataflow/offre-tc/download?provider=ASTUCE&dataFormat=gtfs&dataProfil=ASTUCE",
)
# Positions temps réel des véhicules Transdev Rouen (métro, TEOR, Fast…) au format JSON
GTFS_RT_POSITIONS_JSON = os.getenv(
    "GTFS_RT_POSITIONS_JSON",
    "https://gtfs.bus-tracker.fr/gtfs-rt/tcar/vehicle-positions.json",
)

HTTP_TIMEOUT = 60
USER_AGENT = "EcoLocal/0.1 (projet etudiant M1 IA & Data Ynov Rouen)"
