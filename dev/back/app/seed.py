"""Fills the Riveo schema for tests and demos (D28, D31): zones, tags, merchants, offers, users, passages.

    python -m app.seed --reset                     # Riveo data on top of what the pipelines loaded
    python -m app.seed --reset --keys-out FILE     # also write the demo merchant key to FILE (outside the repo)
    python -m app.seed --reset --demo-pipeline     # ALSO writes random data in the velo schema (needs VELO_URI)
    python -m app.seed --reset --real-data DIR     # ALSO writes Pena's files in the velo schema (D29, needs VELO_URI)

Without --demo-pipeline or --real-data the pipeline schemas are never written nor wiped.

Lovélo readings run every 15 min over the last 4 weeks and 12 h ahead: the readings ahead act as a
simulated live feed, so the affluence stays computable for 12 h after seeding. Re-run to refresh.
Arrivals of bikes rise around events, which is what the affluence index (D10) detects.
"""
import argparse
import math
import os
import random
import secrets
import sys
import uuid
from collections import defaultdict
from datetime import datetime, timedelta, timezone

import psycopg

from app.config import get_settings
from app.domain import security
from app.domain.clock import PARIS
from app.domain.geo import bank_of, distance_m
from app.domain.rules import RULES
from app import real_data
from app.data.sources import VELO
from app.sync import sync, transit_stations

# Zones: real places of the Métropole, approximate centres. (id, name, lat, lon, radius, base points, description)
ZONES = [
    ("quais-rive-droite", "Quais rive droite", 49.4380, 1.0917, 450, 100, "Les quais de la Bourse, au bord de la Seine."),
    ("hotel-de-ville", "Hôtel de Ville", 49.4437, 1.0994, 400, 100, "Place de l'Hôtel de Ville et abbatiale Saint-Ouen."),
    ("vieux-marche", "Vieux-Marché", 49.4426, 1.0870, 350, 100, "La place du Vieux-Marché et ses rues piétonnes."),
    ("gare-rue-verte", "Gare Rive Droite", 49.4490, 1.0940, 400, 100, "Le quartier de la gare et la rue Verte."),
    ("docks-76", "Docks et Luciline", 49.4495, 1.0700, 600, 120, "Les docks et le quartier Luciline, rive droite ouest."),
    ("saint-marc", "Saint-Marc", 49.4390, 1.1045, 400, 100, "Le marché Saint-Marc."),
    ("saint-sever", "Saint-Sever", 49.4309, 1.0864, 450, 120, "Le centre Saint-Sever, rive gauche."),
    ("prairie-saint-sever", "Prairie Saint-Sever", 49.4329, 1.0984, 450, 120, "La prairie et les berges rive gauche."),
    ("jardin-des-plantes", "Jardin des Plantes", 49.4226, 1.0780, 500, 130, "Le jardin des Plantes et ses serres."),
    ("ile-lacroix", "Île Lacroix", 49.4335, 1.1030, 400, 120, "L'île au milieu de la Seine, côté rive gauche."),
    ("quai-rive-gauche", "Quais rive gauche", 49.4372, 1.0760, 500, 120, "Les hangars et les quais rive gauche."),
    ("sotteville-centre", "Sotteville centre", 49.4100, 1.0900, 500, 140, "Le centre de Sotteville-lès-Rouen."),
    ("zenith", "Parc des expositions", 49.4040, 1.0560, 600, 140, "Le parc des expositions, au sud de la Métropole."),
]
NO_STATION_ZONES = {"zenith"}  # D12: shows the "no station" case
EVENT_REACH_M = 300  # people dock their bike close to the event

EVENT_KINDS = [
    ("Marché", ["marché", "local"], ["Marché des producteurs", "Marché de créateurs", "Marché du soir", "Marché solidaire"]),
    ("Atelier", ["atelier", "réparation"], ["Atelier réparation vélo", "Repair café", "Atelier compost", "Atelier couture"]),
    ("Concert", ["musique"], ["Concert sur les quais", "Scène ouverte", "Fanfare du dimanche", "Jazz au jardin"]),
    ("Rencontre", ["débat", "quartier"], ["Rencontre de quartier", "Café citoyen", "Conférence nature en ville"]),
    ("Sport", ["sport", "plein air"], ["Course solidaire", "Yoga en plein air", "Balade à vélo", "Initiation roller"]),
    ("Exposition", ["exposition", "culture"], ["Exposition photo", "Vernissage", "Portes ouvertes d'atelier"]),
]
METRO_STOPS = ["Boulingrin", "Beauvoisine", "Gare - Rue Verte", "Palais de Justice", "Théâtre des Arts",
               "Saint-Sever", "Joffre - Mutualité", "Voltaire", "Léon Blum", "Hôtel de Ville Sotteville",
               "Europe", "Jean Jaurès", "Mairie Saint-Étienne", "Technopôle"]
BUS_LINES = ["T1", "T2", "T3", "T4", "F1", "F2", "F3", "F4", "F5", "F7", "5", "6", "8", "11", "13", "20"]
STREETS = ["Jeanne d'Arc", "République", "Carnot", "Lafayette", "Gambetta", "Pasteur", "Victor Hugo", "Jean Moulin",
           "des Carmes", "Saint-Romain", "Eau de Robec", "Martainville", "Grand Pont", "Bouvreuil", "Crevier",
           "Sotteville", "Elbeuf", "Saint-Julien", "Cauchoise", "Beauvoisine", "du Renard", "Saint-Hilaire"]
MERCHANTS = [
    ("Épicerie vrac", "épicerie"), ("Ressourcerie", "réemploi"), ("Café associatif", "café"),
    ("Librairie indépendante", "librairie"), ("Atelier vélo solidaire", "réparation"), ("Friperie", "réemploi"),
    ("Boulangerie bio", "alimentation"), ("Torréfacteur", "café"), ("Fromagerie", "alimentation"),
    ("Recyclerie", "réemploi"), ("Cordonnerie", "réparation"), ("Primeur local", "alimentation"),
]
MERCHANT_SUFFIXES = ["du Robec", "des Quais", "Saint-Sever", "du Vieux-Marché", "de la Prairie", "Saint-Marc",
                     "des Docks", "du Jardin", "de l'Île", "Beauvoisine", "Martainville", "Cauchoise"]

PIPELINE_TABLES = ["event_lovelo", "event_parkings", "event_occurrences", "events", "lovelo_status",
                   "lovelo_stations", "bike_parkings", "rejects", "pipeline_runs"]
RIVEO_TABLES = ["points_ledger", "vouchers", "voucher_offers", "merchants", "passages", "users", "nfc_tags",
                "transit_stops", "zones"]


def poisson(rng: random.Random, lam: float) -> int:
    if lam <= 0:
        return 0
    limit, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= limit:
            return k
        k += 1


def around(rng: random.Random, lat: float, lon: float, max_m: float) -> tuple[float, float]:
    r = max_m * math.sqrt(rng.random())
    a = rng.random() * 2 * math.pi
    return lat + (r * math.cos(a)) / 111_320, lon + (r * math.sin(a)) / (111_320 * math.cos(math.radians(lat)))


def hourly_rate(local_hour: int) -> float:
    if local_hour < 6:
        return 0.08
    if 7 <= local_hour <= 9 or 17 <= local_hour <= 19:
        return 1.1
    if 22 <= local_hour:
        return 0.3
    return 0.6


def floor_quarter(t: datetime) -> datetime:
    return t.replace(minute=t.minute - t.minute % 15, second=0, microsecond=0)


def copy_rows(conn: psycopg.Connection, table: str, columns: list[str], rows) -> int:
    n = 0
    with conn.cursor().copy(f"COPY {table} ({', '.join(columns)}) FROM STDIN") as cp:
        for row in rows:
            cp.write_row(row)
            n += 1
    return n


def generate(conn: psycopg.Connection, now: datetime, rng: random.Random, users_n: int = 600,
             passages_n: int = 3500, events_n: int = 320, keys_out: str | None = None,
             real_dir: str | None = None, vconn: psycopg.Connection | None = None) -> dict:
    counts: dict[str, int] = {}
    start = floor_quarter(now) - timedelta(days=28)
    feed_end = floor_quarter(now) + timedelta(hours=12)

    # Zones
    zones = []
    for zid, name, lat, lon, radius, base, desc in ZONES:
        zones.append({"zone_id": zid, "name": name, "lat": lat, "lon": lon, "radius_m": radius, "base_points": base,
                      "bank": bank_of(lat, lon), "description": desc})
    counts["zones"] = copy_rows(conn, "zones", ["zone_id", "name", "description", "bank", "lat", "lon", "radius_m",
                                                "base_points", "qr_secret"],
                                ((z["zone_id"], z["name"], z["description"], z["bank"], z["lat"], z["lon"],
                                  z["radius_m"], z["base_points"], secrets.token_bytes(32)) for z in zones))

    # Pipeline data (velo schema): only when asked, through the velo role (--demo-pipeline, --real-data).
    if vconn is not None:
        # Lovélo stations: real ones (D29), or 3 to 4 inside each zone (except NO_STATION_ZONES) plus scattered ones.
        stations = real_data.load_stations(real_dir) if real_dir else []
        for z in ([] if real_dir else zones):
            if z["zone_id"] in NO_STATION_ZONES:
                continue
            for i in range(rng.randint(3, 4)):
                lat, lon = around(rng, z["lat"], z["lon"], z["radius_m"] * 0.7)
                stations.append({"station_id": f"lov-{len(stations) + 1:03d}", "name": f"{z['name']} {chr(65 + i)}",
                                 "lat": lat, "lon": lon, "capacity": rng.randint(16, 30)})
        while not real_dir and len(stations) < 60:
            lat, lon = around(rng, 49.437, 1.090, 3500)
            if any(distance_m(lat, lon, z["lat"], z["lon"]) <= z["radius_m"] + 100 for z in zones if z["zone_id"] in NO_STATION_ZONES):
                continue
            stations.append({"station_id": f"lov-{len(stations) + 1:03d}", "name": f"Rue {rng.choice(STREETS)}",
                             "lat": lat, "lon": lon, "capacity": rng.randint(12, 26)})
        counts["lovelo_stations"] = copy_rows(
            vconn, "lovelo_stations", ["station_id", "name", "address", "lat", "lon", "capacity", "updated_at"],
            ((s["station_id"], s["name"], s.get("address") or f"Rouen ({bank_of(s['lat'], s['lon'])} bank)", s["lat"], s["lon"], s["capacity"], start)
             for s in stations))

        # Events and occurrences: past 4 weeks, next 2 weeks, plus events running now in a few zones.
        events, occurrences = [], []
        if real_dir:
            for e in real_data.load_events(real_dir):
                events.append((e["event_uid"], e["title"], e["keywords"], e["venue_name"], e["address"], e["city"], e["lat"],
                               e["lon"], e["status"], e["url"], e["updated_at"], now))
                for b, en in dict(e["occurrences"]).items():
                    occurrences.append((e["event_uid"], b, en, e["lat"], e["lon"]))
            events_n = 0
        uids = rng.sample(range(10_000_000, 99_999_999), events_n + 20)
        # Events running now, in zones far apart, so that neighbours keep their usual level.
        live_zones = []
        for z in rng.sample([z for z in zones if z["zone_id"] not in NO_STATION_ZONES], len(zones) - 1):
            if len(live_zones) < 3 and all(distance_m(z["lat"], z["lon"], o["lat"], o["lon"]) > 1800 for o in live_zones):
                live_zones.append(z)
        if real_dir:
            live_zones = []  # never invent events next to real ones
        for i in range(events_n + len(live_zones)):
            kind, keywords, titles = rng.choice(EVENT_KINDS)
            if i < len(live_zones):
                z = live_zones[i]
                lat, lon = around(rng, z["lat"], z["lon"], z["radius_m"] * 0.4)
                begin = floor_quarter(now) - timedelta(minutes=15)
                occ = [(begin, begin + timedelta(hours=3))]
                status = 1
            else:
                z = rng.choice(zones)
                r = rng.random()
                if r < 0.05:
                    lat = lon = None
                elif r < 0.85:
                    lat, lon = around(rng, z["lat"], z["lon"], z["radius_m"] * 0.8)
                else:
                    lat, lon = around(rng, 49.437, 1.090, 6000)
                status = rng.choices([1, 2, 4, 5, 6], weights=[85, 3, 3, 3, 6])[0]
                occ = []
                for _ in range(rng.choices([1, 2, 3], weights=[70, 20, 10])[0]):
                    day = now.astimezone(PARIS).date() + timedelta(days=rng.randint(-28, 14))
                    local = datetime(day.year, day.month, day.day, rng.randint(9, 21), rng.choice([0, 30]), tzinfo=PARIS)
                    b = local.astimezone(timezone.utc)
                    occ.append((b, b + timedelta(minutes=rng.choice([60, 90, 120, 180, 240]))))
            uid = uids[i]
            venue = z["name"] if lat is not None else None
            events.append((uid, f"{rng.choice(titles)} · {z['name']}", list(dict.fromkeys([kind.lower(), *keywords])), venue,
                           f"{rng.randint(1, 120)} rue {rng.choice(STREETS)}", "Rouen", lat, lon, status,
                           f"https://openagenda.com/events/demo-{uid}", start, now))
            seen = set()
            for b, e in occ:
                if b not in seen:
                    seen.add(b)
                    occurrences.append((uid, b, e, lat, lon))
        counts["events"] = copy_rows(vconn, "events", ["event_uid", "title", "keywords", "venue_name", "address", "city", "lat",
                                                      "lon", "status", "url", "updated_at", "loaded_at"], events)
        counts["event_occurrences"] = copy_rows(vconn, "event_occurrences", ["event_uid", "begin_ts", "end_ts"],
                                                ((o[0], o[1], o[2]) for o in occurrences))

        # Lovélo readings: random walk, more arrivals before an event nearby, more departures after it.
        near_events: dict[str, list[tuple[datetime, datetime]]] = defaultdict(list)
        for _, b, e, lat, lon in occurrences:
            if lat is None or e - b > timedelta(hours=real_data.LONG_OCCURRENCE_H):
                continue
            for s in stations:
                if distance_m(lat, lon, s["lat"], s["lon"]) <= EVENT_REACH_M:
                    near_events[s["station_id"]].append((b, e))

        def readings():
            step = timedelta(minutes=15)
            for s in stations:
                cap = s["capacity"]
                bikes = s.get("bikes") if s.get("bikes") is not None else rng.randint(cap // 4, cap // 2)
                windows = near_events.get(s["station_id"], [])
                t = start
                while t <= feed_end:
                    lam = hourly_rate(t.astimezone(PARIS).hour) / 2
                    arrivals, departures = poisson(rng, lam), poisson(rng, lam)
                    for b, e in windows:
                        if b - timedelta(minutes=45) <= t <= b + timedelta(minutes=30):
                            arrivals += poisson(rng, 3.0)
                        elif e - timedelta(minutes=15) <= t <= e + timedelta(minutes=45):
                            departures += poisson(rng, 3.0)
                    bikes = max(0, min(cap, bikes + arrivals - departures))
                    ebikes = min(bikes, poisson(rng, 2))
                    yield (s["station_id"], t, bikes, ebikes, cap - bikes, True, True, t)
                    t += step

        counts["lovelo_status"] = copy_rows(vconn, "lovelo_status", ["station_id", "reported_at", "bikes_available",
                                                                    "ebikes_available", "docks_available", "is_renting",
                                                                    "is_returning", "collected_at"], readings())

        # Bike parkings
        def parkings():
            for i in range(260):
                lat, lon = around(rng, 49.437, 1.090, 4000)
                cap = rng.choice([4, 6, 8, 10, 12, 20])
                yield (f"park-{i + 1:04d}", "76540", lat, lon, cap, rng.choice([0, 0, 1, 2]),
                       rng.choice(["arceaux", "râteliers", "abri"]), rng.choice(["public", "public", "privé"]),
                       True, rng.random() < 0.3, rng.random() < 0.15, (now - timedelta(days=rng.randint(30, 400))).date())

        counts["bike_parkings"] = copy_rows(vconn, "bike_parkings", ["parking_id", "city_insee", "lat", "lon", "capacity",
                                                                    "capacity_cargo", "furniture", "access", "is_free",
                                                                    "is_covered", "is_secured", "updated_on"],
                                            real_data.load_parkings(real_dir) if real_dir else parkings())
        # Links computed by distance, as the pipeline does.
        vconn.execute("""INSERT INTO event_lovelo (event_uid, station_id, distance_m)
                        SELECT e.event_uid, s.station_id, distance_m(e.lat, e.lon, s.lat, s.lon)
                        FROM events e JOIN lovelo_stations s ON distance_m(e.lat, e.lon, s.lat, s.lon) <= 500
                        WHERE e.lat IS NOT NULL""")
        vconn.execute("""INSERT INTO event_parkings (event_uid, parking_id, distance_m)
                        SELECT e.event_uid, p.parking_id, distance_m(e.lat, e.lon, p.lat, p.lon)
                        FROM events e JOIN bike_parkings p ON distance_m(e.lat, e.lon, p.lat, p.lon) <= 300
                        WHERE e.lat IS NOT NULL""")

        vconn.commit()  # makes the velo rows visible to the Riveo connection (sync)

    # Transit stops: Axel's stations when the transport schema has them (sync), generated ones otherwise.
    if not transit_stations(conn):
        # Transit stops: a metro line, then bus stops with at least one near each zone.
        stops = []
        metro_path = [(49.4570, 1.0990), (49.4490, 1.0945), (49.4440, 1.0905), (49.4398, 1.0880), (49.4313, 1.0866),
                      (49.4240, 1.0870), (49.4100, 1.0880), (49.3950, 1.0800), (49.3820, 1.0700)]
        for i, name in enumerate(METRO_STOPS):
            f = i / (len(METRO_STOPS) - 1) * (len(metro_path) - 1)
            j = min(int(f), len(metro_path) - 2)
            (la1, lo1), (la2, lo2) = metro_path[j], metro_path[j + 1]
            stops.append((f"metro-{i + 1:02d}", name, "metro", ["M"], la1 + (la2 - la1) * (f - j), lo1 + (lo2 - lo1) * (f - j)))
        for z in zones:
            for _ in range(2):
                lat, lon = around(rng, z["lat"], z["lon"], z["radius_m"] + 200)
                stops.append((f"bus-{len(stops) + 1:03d}", f"{z['name']} · {rng.choice(STREETS)}", "bus",
                              sorted(rng.sample(BUS_LINES, rng.randint(1, 3))), lat, lon))
        while len(stops) < 130:
            lat, lon = around(rng, 49.437, 1.090, 5000)
            stops.append((f"bus-{len(stops) + 1:03d}", f"Rue {rng.choice(STREETS)}", "bus",
                          sorted(rng.sample(BUS_LINES, rng.randint(1, 3))), lat, lon))
        counts["transit_stops"] = copy_rows(conn, "transit_stops", ["stop_id", "name", "kind", "lines", "lat", "lon"], stops)

    # One signed tag per station (transit and Lovélo), then the list used by the historical passages.
    counts.update(sync(conn))
    tags = [{"tag_id": r[0], "stop_kind": r[1], "stop_id": r[2], "lat": r[3], "lon": r[4]} for r in conn.execute(f"""
        SELECT g.tag_id, g.stop_kind, g.stop_id, COALESCE(t.lat, s.lat), COALESCE(t.lon, s.lon)
        FROM nfc_tags g
        LEFT JOIN transit_stops t ON g.stop_kind = 'transit' AND t.stop_id = g.stop_id
        LEFT JOIN "{VELO}".lovelo_stations s ON g.stop_kind = 'lovelo' AND s.station_id = g.stop_id
        WHERE g.active AND COALESCE(t.lat, s.lat) IS NOT NULL""")]
    if not tags:
        raise SystemExit("Aucune station ni arrêt : chargez les pipelines, ou ajoutez --demo-pipeline.")

    # Users
    users = []
    for _ in range(users_n):
        users.append((uuid.uuid4(), security.token_hash(secrets.token_urlsafe(16)),
                      now - timedelta(days=28, hours=rng.randint(0, 24 * 10))))
    counts["users"] = copy_rows(conn, "users", ["user_id", "token_hash", "created_at"], users)

    # Historical passages, respecting D16 and D17.
    passages, ledger = [], []
    credited_by_user: dict[uuid.UUID, list[tuple[datetime, int]]] = defaultdict(list)
    per_day: dict[tuple, int] = defaultdict(int)
    per_zone_day: set = set()
    attempts = 0
    while len(passages) < passages_n and attempts < passages_n * 5:
        attempts += 1
        user_id = rng.choice(users)[0]
        z = rng.choice(zones)
        local_day = (now.astimezone(PARIS) - timedelta(days=rng.randint(1, 27))).date()
        outcome = rng.choices(["credited", "expired_open", "expired_transport"], weights=[78, 12, 10])[0]
        if outcome == "credited" and ((user_id, z["zone_id"], local_day) in per_zone_day
                                      or per_day[(user_id, local_day)] >= RULES.max_credited_per_day):
            continue
        opened = datetime(local_day.year, local_day.month, local_day.day, rng.randint(8, 21), rng.randint(0, 59),
                          tzinfo=PARIS).astimezone(timezone.utc)
        tier = rng.choices([1, 2, 3], weights=[60, 28, 12])[0]
        index = round({1: rng.uniform(0.6, 1.19), 2: rng.uniform(1.2, 1.79), 3: rng.uniform(1.8, 3.2)}[tier], 3)
        row = {"passage_id": uuid.uuid4(), "user_id": user_id, "zone_id": z["zone_id"], "status": "expired",
               "local_day": local_day, "opened_at": opened, "base_points": z["base_points"],
               "affluence_index": index, "affluence_tier": tier, "transport_at": None, "transport_tag_id": None,
               "transport_stop_kind": None, "transport_stop_id": None, "crossing_bonus": None, "multiplier": None,
               "presence_at": None, "presence_distance_m": None, "credited_points": None, "credited_at": None}
        if outcome != "expired_open":
            tag = rng.choice(tags)
            crossing = bank_of(tag["lat"], tag["lon"]) != z["bank"]
            row.update(transport_at=opened + timedelta(minutes=rng.randint(2, 30)), transport_tag_id=tag["tag_id"],
                       transport_stop_kind=tag["stop_kind"], transport_stop_id=tag["stop_id"], crossing_bonus=crossing,
                       multiplier=tier + (RULES.crossing_bonus if crossing else 0))
        if outcome == "credited":
            presence = row["transport_at"] + timedelta(minutes=rng.randint(4, 55))
            points = z["base_points"] * row["multiplier"]
            row.update(status="credited", presence_at=presence, presence_distance_m=round(rng.uniform(5, z["radius_m"]), 1),
                       credited_points=points, credited_at=presence)
            per_zone_day.add((user_id, z["zone_id"], local_day))
            per_day[(user_id, local_day)] += 1
            ledger.append((user_id, points, "passage", row["passage_id"], None, presence))
            credited_by_user[user_id].append((presence, points))
        passages.append(row)
    cols = list(passages[0].keys())
    counts["passages"] = copy_rows(conn, "passages", cols, ([p[c] for c in cols] for p in passages))

    # Merchants and offers (fictional). One demo merchant whose key can be written outside the repo.
    merchants, offers = [], []
    demo_key = None
    for i in range(24):
        base, category = MERCHANTS[i % len(MERCHANTS)]
        z = zones[i % len(zones)]
        lat, lon = around(rng, z["lat"], z["lon"], z["radius_m"])
        key = secrets.token_urlsafe(24)
        if i == 0:
            demo_key = key
        merchants.append((uuid.uuid4(), f"{base} {MERCHANT_SUFFIXES[i % len(MERCHANT_SUFFIXES)]}", category,
                          f"{rng.randint(1, 90)} rue {rng.choice(STREETS)}, Rouen", lat, lon, security.token_hash(key)))
    counts["merchants"] = copy_rows(conn, "merchants", ["merchant_id", "name", "category", "address", "lat", "lon",
                                                        "api_key_hash"], merchants)
    for i, m in enumerate(merchants):
        for value in ([300, 500] if i == 0 else rng.sample([300, 500, 800, 1000, 1500, 2000], 2)):
            offers.append((uuid.uuid4(), m[0], f"Bon de {value // 100} € chez {m[1]}", value, value * 2))
    counts["voucher_offers"] = copy_rows(conn, "voucher_offers", ["offer_id", "merchant_id", "title", "value_cents",
                                                                  "points_cost"], offers)

    # Vouchers: users spend part of what they earned, the balance never goes negative.
    vouchers = []
    for user_id, credits in credited_by_user.items():
        credits.sort()
        balance = 0
        for when, points in credits:
            balance += points
            if rng.random() < 0.35:
                affordable = [o for o in offers if o[4] <= balance]
                if not affordable:
                    continue
                o = rng.choice(affordable)
                issued = when + timedelta(hours=rng.randint(1, 30))
                if issued >= now:
                    continue
                balance -= o[4]
                voucher_id = uuid.uuid4()
                redeemed_at = issued + timedelta(days=rng.randint(1, 6)) if rng.random() < 0.6 else None
                if redeemed_at and redeemed_at >= now:
                    redeemed_at = None
                vouchers.append((voucher_id, user_id, o[0], security.new_voucher_code(),
                                 "redeemed" if redeemed_at else "issued", issued,
                                 issued + timedelta(days=RULES.voucher_validity_days), redeemed_at))
                ledger.append((user_id, -o[4], "voucher", None, voucher_id, issued))
    counts["vouchers"] = copy_rows(conn, "vouchers", ["voucher_id", "user_id", "offer_id", "code", "status", "issued_at",
                                                      "expires_at", "redeemed_at"], vouchers)
    counts["points_ledger"] = copy_rows(conn, "points_ledger", ["user_id", "amount", "reason", "passage_id",
                                                                "voucher_id", "created_at"], ledger)
    if keys_out:
        with open(keys_out, "w", encoding="utf-8") as f:
            f.write(f"# Demo merchant generated on {now.isoformat()}\nDEMO_MERCHANT_ID={merchants[0][0]}\n"
                    f"DEMO_MERCHANT_NAME={merchants[0][1]}\nDEMO_MERCHANT_KEY={demo_key}\n")
    return counts


def reset(conn: psycopg.Connection, vconn: psycopg.Connection | None) -> None:
    conn.execute(f"TRUNCATE {', '.join(RIVEO_TABLES)} RESTART IDENTITY CASCADE")
    if vconn is not None:
        vconn.execute(f"TRUNCATE {', '.join(PIPELINE_TABLES)} RESTART IDENTITY CASCADE")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--reset", action="store_true", help="vide les tables avant de générer")
    parser.add_argument("--seed", type=int, default=None, help="graine du hasard (reproductible)")
    parser.add_argument("--users", type=int, default=600)
    parser.add_argument("--passages", type=int, default=3500)
    parser.add_argument("--events", type=int, default=320)
    parser.add_argument("--demo-pipeline", action="store_true", help="génère aussi des données aléatoires dans le schéma velo")
    parser.add_argument("--real-data", help="dossier des fichiers réels du pipeline (Lovélo GBFS, OpenAgenda, stationnements)")
    parser.add_argument("--keys-out", help="fichier (hors dépôt) où écrire la clé du commerce de démonstration")
    args = parser.parse_args()
    get_settings()
    url = os.getenv("OWNER_URI")
    if not url:
        sys.exit("OWNER_URI manquant (rôle riveo_owner).")
    velo_url = os.getenv("VELO_URI")
    if (args.demo_pipeline or args.real_data) and not velo_url:
        sys.exit("VELO_URI manquant : --demo-pipeline et --real-data écrivent dans le schéma velo.")
    rng = random.Random(args.seed)
    now = datetime.now(timezone.utc)
    vconn = psycopg.connect(velo_url) if (args.demo_pipeline or args.real_data) else None
    with psycopg.connect(url) as conn:
        if args.reset:
            reset(conn, vconn)
        elif conn.execute("SELECT EXISTS (SELECT 1 FROM zones)").fetchone()[0]:
            sys.exit("La base contient déjà des zones : relancez avec --reset.")
        counts = generate(conn, now, rng, args.users, args.passages, args.events, args.keys_out,
                          args.real_data, vconn)
        if vconn is not None:
            vconn.commit()
        conn.commit()
    if vconn is not None:
        vconn.close()
    for table, n in counts.items():
        print(f"{table:20} {n:>8}")


if __name__ == "__main__":
    main()
