"""Reads the Lovélo history of the pipeline and evaluates the affluence of zones (D10)."""
from datetime import datetime

import psycopg

from app.data.sources import COUNTERS, VELO, exists
from app.domain.affluence import Affluence, AffluenceInputs, evaluate
from app.domain.rules import RULES

# Arrivals = positive variations of bikes_available between two readings of a station, plus the bikes
# counted by the fil rouge counters inside the zone (hours starting in the window), when they exist (D31).
# Window k = 0 is "now"; k = 1..weeks are the same slot 7, 14, 21, 28 days earlier.
AFFLUENCE_SQL = """
WITH zs AS (
    SELECT zone_id, lat, lon, radius_m FROM zones
    WHERE %(zone_ids)s::text[] IS NULL OR zone_id = ANY(%(zone_ids)s::text[])
),
zst AS (
    SELECT zs.zone_id, s.station_id
    FROM zs JOIN "{velo}".lovelo_stations s ON distance_m(zs.lat, zs.lon, s.lat, s.lon) <= zs.radius_m
),
win AS (
    SELECT k, %(at)s::timestamptz - make_interval(days => 7 * k) AS t_end
    FROM generate_series(0, %(weeks)s) AS k
),
rd AS (
    SELECT zst.zone_id, w.k, w.t_end, st.reported_at,
           st.bikes_available - lag(st.bikes_available)
               OVER (PARTITION BY zst.zone_id, w.k, st.station_id ORDER BY st.reported_at) AS delta
    FROM zst
    CROSS JOIN win w
    JOIN "{velo}".lovelo_status st ON st.station_id = zst.station_id
                         AND st.reported_at >  w.t_end - make_interval(mins => %(minutes)s + 30)
                         AND st.reported_at <= w.t_end
),
agg_l AS (
    SELECT zone_id, k,
           COALESCE(SUM(GREATEST(delta, 0)) FILTER (WHERE reported_at > t_end - make_interval(mins => %(minutes)s)), 0) AS arrivals,
           COUNT(*) FILTER (WHERE reported_at > t_end - make_interval(mins => %(minutes)s)) AS readings
    FROM rd GROUP BY zone_id, k
),
{counters_cte}
agg AS (
    SELECT zone_id, k, SUM(arrivals) AS arrivals, SUM(readings) AS readings
    FROM (SELECT * FROM agg_l {counters_union}) u GROUP BY zone_id, k
)
SELECT zs.zone_id,
       (SELECT COUNT(*) FROM zst WHERE zst.zone_id = zs.zone_id) {counters_count} AS stations,
       COALESCE(a0.readings, 0) AS live_readings,
       a0.arrivals AS live_arrivals,
       (SELECT COUNT(*) FROM agg WHERE agg.zone_id = zs.zone_id AND agg.k > 0 AND agg.readings > 0) AS reference_weeks,
       (SELECT AVG(arrivals) FROM agg WHERE agg.zone_id = zs.zone_id AND agg.k > 0 AND agg.readings > 0) AS reference_arrivals
FROM zs LEFT JOIN agg a0 ON a0.zone_id = zs.zone_id AND a0.k = 0
"""

COUNTERS_CTE = """
zc AS (
    SELECT zs.zone_id, c.counter_id
    FROM zs JOIN "{counters}".counters c ON c.lat IS NOT NULL AND distance_m(zs.lat, zs.lon, c.lat, c.lon) <= zs.radius_m
),
agg_c AS (
    SELECT zc.zone_id, w.k, SUM(h.passages)::numeric AS arrivals, COUNT(*) AS readings
    FROM zc CROSS JOIN win w
    JOIN "{counters}".counts_hourly h ON h.counter_id = zc.counter_id AND h.passages IS NOT NULL
                                     AND h.ts > w.t_end - make_interval(mins => %(minutes)s) AND h.ts <= w.t_end
    GROUP BY zc.zone_id, w.k
),"""


def _sql(with_counters: bool) -> str:
    return (AFFLUENCE_SQL
            .replace("{counters_cte}", COUNTERS_CTE if with_counters else "")
            .replace("{counters_union}", "UNION ALL SELECT * FROM agg_c" if with_counters else "")
            .replace("{counters_count}", "+ (SELECT COUNT(*) FROM zc WHERE zc.zone_id = zs.zone_id)" if with_counters else "")
            .replace("{velo}", VELO).replace("{counters}", COUNTERS))


def zone_affluence(conn: psycopg.Connection, at: datetime, zone_ids: list[str] | None = None) -> dict[str, Affluence]:
    with_counters = exists(conn, f'"{COUNTERS}".counts_hourly') and exists(conn, f'"{COUNTERS}".counters')
    rows = conn.execute(
        _sql(with_counters),
        {"zone_ids": zone_ids, "at": at, "weeks": RULES.affluence_reference_weeks, "minutes": RULES.affluence_window_min},
    ).fetchall()
    return {
        r["zone_id"]: evaluate(AffluenceInputs(
            stations=r["stations"],
            live_readings=r["live_readings"],
            live_arrivals=None if r["live_arrivals"] is None else float(r["live_arrivals"]),
            reference_weeks=r["reference_weeks"],
            reference_arrivals=None if r["reference_arrivals"] is None else float(r["reference_arrivals"]),
        ))
        for r in rows
    }
