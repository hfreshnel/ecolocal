"""Distances and Seine banks in Rouen."""
import math

EARTH_RADIUS_M = 6_371_000

# Approximate course of the Seine through Rouen, west to east (lon, lat). D13: to be replaced by a real
# river shape; good enough to tell the north (right) bank from the south (left) bank in the city.
SEINE = [
    (1.000, 49.4520),
    (1.040, 49.4475),
    (1.062, 49.4432),
    (1.075, 49.4400),
    (1.085, 49.4372),
    (1.095, 49.4355),
    (1.105, 49.4340),
    (1.115, 49.4300),
    (1.130, 49.4230),
    (1.160, 49.4100),
]


def distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Haversine, same formula as the SQL function distance_m of the pipeline."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(a))


def river_lat(lon: float) -> float:
    if lon <= SEINE[0][0]:
        return SEINE[0][1]
    for (x1, y1), (x2, y2) in zip(SEINE, SEINE[1:]):
        if lon <= x2:
            return y1 + (y2 - y1) * (lon - x1) / (x2 - x1)
    return SEINE[-1][1]


def bank_of(lat: float, lon: float) -> str:
    """'right' north of the river, 'left' south of it."""
    return "right" if lat >= river_lat(lon) else "left"
