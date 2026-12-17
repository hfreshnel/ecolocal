"""The database shared with the two pipelines (D31): each pipeline writes its schema, Riveo reads them."""
from datetime import timedelta

import psycopg
import pytest
from psycopg.rows import dict_row

from app.data.affluence import zone_affluence
from app.sync import sync
from tests.conftest import NOW, ZONES


def test_p1_pipelines_write_their_schema_only(env):
    with psycopg.connect(env.velo_uri) as velo:
        assert velo.execute("SHOW search_path").fetchone()[0] == "velo"  # Pena's unqualified tables land in velo
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            velo.execute("DELETE FROM riveo.users")
    with psycopg.connect(env.metropole_uri) as metro:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            metro.execute("DELETE FROM velo.events")


def test_p2_fil_rouge_reload_keeps_riveo(env):
    """The fil rouge script starts with DROP TABLE ... CASCADE: Riveo must not depend on its tables."""
    with psycopg.connect(env.metropole_uri, autocommit=True) as metro:
        metro.execute("DROP TABLE public.counts_hourly, public.counters CASCADE")
        metro.execute("""CREATE TABLE public.counters (counter_id text PRIMARY KEY, name text, lat float8, lon float8);
                         CREATE TABLE public.counts_hourly (counter_id text NOT NULL, ts timestamptz NOT NULL,
                                                            passages integer, status text)""")
    with psycopg.connect(env.app_uri) as conn:
        assert conn.execute("SELECT COUNT(*) FROM zones").fetchone()[0] == len(ZONES)
        assert conn.execute("SELECT COUNT(*) FROM public.counters").fetchone()[0] == 0  # new table readable


def test_p3_counters_raise_affluence(env):
    lat, lon = ZONES["calm-left"][:2]
    with psycopg.connect(env.metropole_uri) as metro:
        metro.execute("INSERT INTO public.counters VALUES ('c-left', 'Pont Boieldieu', %s, %s)", (lat, lon))
        for k in range(5):  # 30 bikes per hour usually, 120 now
            metro.execute("INSERT INTO public.counts_hourly VALUES ('c-left', %s, %s, 'brut')",
                          (NOW - timedelta(days=7 * k, minutes=30), 120 if k == 0 else 30))
        metro.commit()
    try:
        with psycopg.connect(env.owner_uri, row_factory=dict_row) as conn:
            a = zone_affluence(conn, NOW, ["calm-left"])["calm-left"]
        assert a.tier == 3
    finally:
        with psycopg.connect(env.metropole_uri, autocommit=True) as metro:
            metro.execute("DELETE FROM public.counts_hourly; DELETE FROM public.counters")


def test_p4_sync_copies_axel_stations_and_tags_them(env):
    with psycopg.connect(env.metropole_uri) as metro:
        metro.execute("""INSERT INTO transport.feeds (gtfs_version, feed_version, feed_start_date, feed_end_date,
                             source_archive, source_sha256, source_url, data_nature)
                         VALUES ('v1', 'v1', '2026-09-01', '2027-07-01', 'a.zip', repeat('a', 64), 'u', 'official_reference')""")
        metro.execute("""INSERT INTO transport.agencies (gtfs_version, agency_id, agency_name, agency_timezone, data_nature)
                         VALUES ('v1', 'TCAR', 'Astuce', 'Europe/Paris', 'official_reference')""")
        metro.execute("INSERT INTO transport.services (gtfs_version, service_id) VALUES ('v1', 'w')")
        metro.execute("""INSERT INTO transport.routes (gtfs_version, route_id, agency_id, route_type, mode, route_family,
                             route_short_name, data_nature)
                         VALUES ('v1', 'M', 'TCAR', 1, 'metro', 'metro', 'M', 'official_reference'),
                                ('v1', 'F1', 'TCAR', 3, 'bus', 'fast', 'F1', 'official_reference')""")
        metro.execute("""INSERT INTO transport.stops (gtfs_version, stop_id, stop_name, stop_lat, stop_lon, location_type,
                             parent_station, station_id, station_route_count, station_outgoing_transfers, data_nature)
                         VALUES ('v1', 'S1', 'Théâtre des Arts', 49.4398, 1.0880, 1, NULL, 'S1', 2, 0, 'official_reference'),
                                ('v1', 'Q1', 'Théâtre des Arts', 49.4398, 1.0880, 0, 'S1', 'S1', 2, 0, 'official_reference')""")
        metro.execute("""INSERT INTO transport.service_profiles (gtfs_version, service_id, route_id, direction_id, stop_id,
                             station_id, service_hour, day_offset, clock_hour, scheduled_calls, scheduled_trips,
                             regular_pickups, regular_drop_offs, first_departure_seconds, last_departure_seconds, data_nature)
                         VALUES ('v1', 'w', 'M', 0, 'Q1', 'S1', 8, 0, 8, 6, 6, 6, 6, 28800, 32000, 'scheduled'),
                                ('v1', 'w', 'F1', 0, 'Q1', 'S1', 8, 0, 8, 4, 4, 4, 4, 28800, 32000, 'scheduled')""")
        metro.commit()
    with psycopg.connect(env.owner_uri) as conn:
        out = sync(conn)
        row = conn.execute("SELECT kind, lines FROM transit_stops WHERE stop_id = 'astuce-S1'").fetchone()
        tag = conn.execute("SELECT active FROM nfc_tags WHERE stop_kind = 'transit' AND stop_id = 'astuce-S1'").fetchone()
        conn.rollback()  # keeps the fixtures of the other tests
    assert out["transit_stations"] == 1 and row == ("metro", ["F1", "M"]) and tag == (True,)


def test_p5_sources_and_sync_routes(client, admin):
    assert client.get("/admin/sources").status_code == 401
    by = {s["source"]: s for s in client.get("/admin/sources", headers=admin).json()}
    assert by["velo"]["loaded"] and by["velo"]["figures"]["evenements"] == 5
    assert by["velo"]["figures"]["dernier_releve"].startswith("2026-12-16T17:37")  # the future reading counts
    assert not by["compteurs"]["loaded"]  # tables exist but are empty
    assert by["transport"]["loaded"] == (by["transport"]["figures"]["version_gtfs"] is not None)
    assert by["riveo"]["figures"]["zones"] == len(ZONES)
    r = client.post("/admin/sync", headers=admin)
    assert r.status_code == 200 and r.json()["lovelo_tags_created"] == 6  # fixture stations had no tag
