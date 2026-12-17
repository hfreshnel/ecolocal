"""Tests run on a real PostgreSQL server, in a database `riveo_test` rebuilt at each session (D31).

    RIVEO_ENV_FILE=<env file with TEST_ADMIN_URL> pytest dev/back/tests

TEST_ADMIN_URL is a role allowed to create databases and roles (local postgres, Coolify, Neon owner).
The session runs app.setup_db with test_ roles and the pipelines' real schemas (pipelines/*.sql), then
writes the pipeline fixtures with the velo role and the Riveo fixtures with the owner role.
"""
import os
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

import psycopg
import pytest
from fastapi.testclient import TestClient

from app import config
from app.domain.clock import utc_now
from app.migrate import migrate
from app.setup_db import setup

NOW = datetime(2026, 12, 16, 17, 7, 30, tzinfo=timezone.utc)  # Wednesday 18:07 in Paris
ADMIN_KEY = "test-admin-" + secrets.token_hex(8)

# Zone centres (lat, lon) and banks used by the tests.
ZONES = {
    "busy-right": (49.4380, 1.0917, "right", 400, 100),   # big live arrivals -> x3
    "calm-left": (49.4309, 1.0864, "left", 400, 120),     # same as usual -> x1
    "empty-left": (49.4226, 1.0780, "left", 400, 130),    # no station -> unknown
    "stale-right": (49.4437, 1.0994, "right", 300, 100),  # readings stopped 3 h ago -> unknown
    "new-right": (49.4426, 1.0870, "right", 300, 100),    # 8 days of history only -> unknown
}
TAGS = {
    "tag_right": ("04A1B2C3D4E5F6", "transit", "stop-right", bytes(range(16))),
    "tag_left": ("04F6E5D4C3B2A1", "transit", "stop-left", bytes(range(16, 32))),
}


@dataclass
class Clock:
    now: datetime = NOW

    def __call__(self) -> datetime:
        return self.now


@dataclass
class Env:
    owner_uri: str
    app_uri: str
    velo_uri: str
    metropole_uri: str = ""
    clock: Clock = field(default_factory=Clock)


def _admin_url() -> str:
    config.get_settings.cache_clear()
    config.get_settings()  # loads RIVEO_ENV_FILE into os.environ
    admin = os.getenv("TEST_ADMIN_URL")
    if not admin:
        pytest.exit("TEST_ADMIN_URL est requis : les tests tournent sur une vraie base PostgreSQL.", 2)
    return admin


def _readings(station: str, capacity: int, start: datetime, end: datetime, busy_from: datetime | None):
    """Alternating 10/11 bikes (2 arrivals per hour); +3 bikes per step from busy_from on."""
    t, k, bikes = start, 0, 10
    while t <= end:
        if busy_from and t > busy_from:
            bikes = min(capacity, bikes + 3)
        else:
            bikes = 10 + (k % 2)
        yield (station, t, bikes, 0, capacity - bikes, True, True, t)
        t += timedelta(minutes=15)
        k += 1


def _fixtures(conn: psycopg.Connection, velo: psycopg.Connection) -> None:
    for zid, (lat, lon, bank, radius, base) in ZONES.items():
        conn.execute("""INSERT INTO zones (zone_id, name, description, bank, lat, lon, radius_m, base_points, qr_secret)
                        VALUES (%s, %s, '', %s, %s, %s, %s, %s, %s)""",
                     (zid, zid.replace("-", " ").title(), bank, lat, lon, radius, base, secrets.token_bytes(32)))
    start = NOW - timedelta(days=29)
    plan = {  # zone -> (stations, history start, history end, busy_from)
        "busy-right": (2, start, NOW, NOW - timedelta(minutes=60)),
        "calm-left": (2, start, NOW, None),
        "stale-right": (1, start, NOW - timedelta(hours=3), None),
        "new-right": (1, NOW - timedelta(days=8), NOW, None),
    }
    for zid, (n, h_start, h_end, busy_from) in plan.items():
        lat, lon = ZONES[zid][:2]
        for i in range(n):
            sid = f"lov-{zid}-{i}"
            velo.execute("INSERT INTO lovelo_stations (station_id, name, lat, lon, capacity) VALUES (%s, %s, %s, %s, 40)",
                         (sid, f"Station {zid} {i}", lat + 0.0003 * i, lon + 0.0003 * i))
            with velo.cursor().copy("COPY lovelo_status (station_id, reported_at, bikes_available, ebikes_available, "
                                    "docks_available, is_renting, is_returning, collected_at) FROM STDIN") as cp:
                for row in _readings(sid, 40, h_start, h_end, busy_from):
                    cp.write_row(row)
    # A reading dated in the future must never be shown as the latest one.
    velo.execute("""INSERT INTO lovelo_status (station_id, reported_at, bikes_available, docks_available)
                    VALUES ('lov-busy-right-0', %s, 1, 39)""", (NOW + timedelta(minutes=30),))
    conn.execute("""INSERT INTO transit_stops (stop_id, name, kind, lines, lat, lon) VALUES
                    ('stop-right', 'Théâtre des Arts', 'metro', '{M}', 49.4398, 1.0880),
                    ('stop-left', 'Saint-Sever', 'bus', '{F1,T1}', 49.4313, 1.0866),
                    ('stop-far', 'Technopôle', 'bus', '{T4}', 49.3820, 1.0700)""")
    for tag_id, kind, stop_id, key in TAGS.values():
        conn.execute("INSERT INTO nfc_tags (tag_id, stop_kind, stop_id, aes_key) VALUES (%s, %s, %s, %s)",
                     (tag_id, kind, stop_id, key))
    today = NOW + timedelta(hours=1)
    events = [  # uid, title, lat, lon, status, begin
        (1, "Concert sur les quais", 49.4381, 1.0915, 1, today),
        (2, "Marché du soir", 49.4310, 1.0866, 1, NOW + timedelta(days=1)),
        (3, "Atelier annulé", 49.4381, 1.0916, 6, today),
        (4, "Événement sans lieu", None, None, 1, today),
        (5, "Course à Elbeuf", 49.2900, 1.0100, 1, today),
    ]
    for uid, title, lat, lon, status, begin in events:
        velo.execute("INSERT INTO events (event_uid, title, keywords, lat, lon, status) VALUES (%s, %s, '{test}', %s, %s, %s)",
                     (uid, title, lat, lon, status))
        velo.execute("INSERT INTO event_occurrences (event_uid, begin_ts, end_ts) VALUES (%s, %s, %s)",
                     (uid, begin, begin + timedelta(hours=2)))


@pytest.fixture(scope="session")
def env() -> Env:
    urls = setup(_admin_url(), database="riveo_test", prefix="test_", drop=True, pipeline_schemas=True)
    owner, app_uri, velo_uri = urls["OWNER_URI"], urls["DATABASE_URL"], urls["VELO_URI"]
    with psycopg.connect(owner) as conn:
        first = [r[0] for r in conn.execute("SELECT filename FROM schema_migrations ORDER BY 1")]
    second = migrate(owner, verbose=False)
    with psycopg.connect(owner) as conn, psycopg.connect(velo_uri) as velo:
        _fixtures(conn, velo)
        velo.commit()
        conn.commit()
    os.environ["DATABASE_URL"] = app_uri
    os.environ["RIVEO_ADMIN_KEY"] = ADMIN_KEY
    config.get_settings.cache_clear()
    e = Env(owner, app_uri, velo_uri, urls["METROPOLE_URI"])
    e.migrations = (first, second)  # type: ignore[attr-defined]
    return e


@pytest.fixture
def client(env: Env):
    from app.main import app

    env.clock.now = NOW
    app.dependency_overrides[utc_now] = env.clock
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def admin() -> dict:
    return {"X-Admin-Key": ADMIN_KEY}


def new_user(client: TestClient) -> dict:
    r = client.post("/users")
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}
