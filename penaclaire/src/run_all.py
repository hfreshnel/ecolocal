"""Lance toute la chaîne EcoLocal : événements -> transport -> croisement."""
from __future__ import annotations

import logging
import sys
from datetime import datetime

import config as C

log_file = C.LOGS / f"run_{datetime.now():%Y%m%d_%H%M%S}.log"
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
    handlers=[logging.StreamHandler(sys.stdout), logging.FileHandler(log_file, encoding="utf-8")],
)

import build_dataset  # noqa: E402
import collect_openagenda  # noqa: E402
import collect_transport  # noqa: E402

if __name__ == "__main__":
    collect_openagenda.run()
    collect_transport.download_gtfs()
    collect_transport.build_tables()
    try:
        collect_transport.snapshot_realtime()
    except Exception as e:  # le temps réel est un bonus, on ne bloque pas la chaîne
        logging.warning("Temps réel indisponible : %s", e)
    build_dataset.run()
    logging.info("Terminé. Journal : %s", log_file)
