"""Where the pipelines' data lives (D31). Schema names can be changed by environment variables.

    velo       Pena's pipeline: Lovélo stations and readings, OpenAgenda events, bike parkings
    transport  Axel's Astuce network: stops, routes, service profiles (feeds give the GTFS version)
    public     fil rouge: bike counters (counters, counts_hourly)
"""
import os

import psycopg
import psycopg.rows

VELO = os.getenv("RIVEO_VELO_SCHEMA", "velo")
TRANSPORT = os.getenv("RIVEO_TRANSPORT_SCHEMA", "transport")
COUNTERS = os.getenv("RIVEO_COUNTERS_SCHEMA", "public")


def exists(conn: psycopg.Connection, qualified: str) -> bool:
    """True when the pipeline has created this table or view (works with any row factory)."""
    with conn.cursor(row_factory=psycopg.rows.tuple_row) as cur:
        return cur.execute("SELECT to_regclass(%s) IS NOT NULL", (qualified,)).fetchone()[0]
