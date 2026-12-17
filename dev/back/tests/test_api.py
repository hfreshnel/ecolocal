"""A, B, D, E, F, G3: API on a real database."""
import threading
from datetime import timedelta

import psycopg
import pytest

from app.data import db
from app.domain import proofs
from tests.conftest import NOW, TAGS, ZONES, new_user


# ---------------------------------------------------------------- helpers
def tap(client, admin, tag_name: str) -> dict:
    r = client.post(f"/admin/tags/{TAGS[tag_name][0]}/tap", headers=admin)
    assert r.status_code == 200, r.text
    t = r.json()
    return {"tag_id": t["tag_id"], "counter": t["counter"], "signature": t["signature"]}


def qr(client, admin, zone_id: str) -> str:
    r = client.get(f"/admin/zones/{zone_id}/display-code", headers=admin)
    assert r.status_code == 200, r.text
    return r.json()["qr"]


def at_zone(zone_id: str) -> dict:
    lat, lon = ZONES[zone_id][:2]
    return {"lat": lat + 0.0005, "lon": lon}  # ~55 m from the centre


def open_p(client, user, zone_id: str):
    return client.post("/passages", json={"zone_id": zone_id}, headers=user)


def full_passage(client, admin, user, zone_id: str, tag_name: str = "tag_right") -> dict:
    r = open_p(client, user, zone_id)
    assert r.status_code == 201, r.text
    pid = r.json()["passage_id"]
    r = client.post(f"/passages/{pid}/transport", json=tap(client, admin, tag_name), headers=user)
    assert r.status_code == 200, r.text
    r = client.post(f"/passages/{pid}/presence", json={"qr": qr(client, admin, zone_id), **at_zone(zone_id)}, headers=user)
    assert r.status_code == 200, r.text
    return r.json()


# ---------------------------------------------------------------- A. foundation
def test_a1_health_does_not_touch_database(client, monkeypatch):
    def refuse(*_a, **_k):
        raise AssertionError("database opened")

    monkeypatch.setattr(db, "connect", refuse)
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_a2_health_db(client):
    r = client.get("/health/db")
    assert r.status_code == 200 and r.json()["status"] == "ok" and r.json()["zones"] == len(ZONES)


def test_a3_migrations_replayable(env):
    first, second = env.migrations
    assert first == ["003_riveo.sql"] and second == []


def test_a4_app_role_cannot_write_pipeline(env):
    with psycopg.connect(env.app_uri) as conn:
        for sql in ["INSERT INTO velo.events (event_uid, title) VALUES (999, 'x')", "DELETE FROM velo.lovelo_status",
                    "UPDATE velo.event_occurrences SET end_ts = end_ts", "DELETE FROM public.counts_hourly",
                    "INSERT INTO transport.agencies (gtfs_version, agency_id, agency_name, agency_timezone, data_nature) "
                    "VALUES ('x', 'x', 'x', 'Europe/Paris', 'official_reference')"]:
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                conn.execute(sql)
            conn.rollback()
        assert conn.execute("SELECT COUNT(*) FROM velo.events").fetchone()[0] == 5


# ---------------------------------------------------------------- B. map data
def test_b1_zones(client):
    r = client.get("/zones")
    assert r.status_code == 200
    zones = {z["zone_id"]: z for z in r.json()}
    assert set(zones) == set(ZONES)
    z = zones["busy-right"]
    assert z["bank"] == "right" and z["radius_m"] == 400 and z["base_points"] == 100
    assert set(z["affluence"]) >= {"index", "tier", "label", "data_status"}
    assert z["events_today"] == 1  # the cancelled one is excluded


def test_b2_zone_detail(client):
    r = client.get("/zones/busy-right")
    assert r.status_code == 200
    body = r.json()
    assert [e["title"] for e in body["events"]] == ["Concert sur les quais"]
    kinds = {s["kind"] for s in body["stops"]}
    assert {"metro", "lovelo"} <= kinds
    lovelo = {s["stop_id"]: s for s in body["stops"] if s["kind"] == "lovelo"}["lov-busy-right-0"]
    assert lovelo["bikes_available"] is not None and lovelo["docks_available"] is not None
    assert lovelo["reported_at"] == NOW.isoformat().replace("+00:00", "Z") and lovelo["bikes_available"] != 1
    assert client.get("/zones/calm-left").json()["events"][0]["title"] == "Marché du soir"  # tomorrow
    assert client.get("/zones/nowhere").status_code == 404


def test_b3_events(client):
    r = client.get("/events", params={"from": (NOW - timedelta(hours=1)).isoformat(),
                                      "to": (NOW + timedelta(days=2)).isoformat()})
    assert r.status_code == 200
    events = r.json()
    titles = [e["title"] for e in events]
    assert "Atelier annulé" not in titles
    assert {"Concert sur les quais", "Marché du soir", "Événement sans lieu", "Course à Elbeuf"} == set(titles)
    assert [e["begins_at"] for e in events] == sorted(e["begins_at"] for e in events)
    by_title = {e["title"]: e["zone_id"] for e in events}
    assert by_title["Concert sur les quais"] == "busy-right" and by_title["Course à Elbeuf"] is None
    assert client.get("/events", params={"zone_id": "calm-left", "to": (NOW + timedelta(days=2)).isoformat()}).json()[0]["title"] == "Marché du soir"
    assert client.get("/events", params={"from": NOW.isoformat(), "to": (NOW - timedelta(hours=1)).isoformat()}).status_code == 422


def test_b4_stops(client):
    assert {s["kind"] for s in client.get("/stops", params={"kind": "bus"}).json()} == {"bus"}
    near = client.get("/stops", params={"lat": 49.4313, "lon": 1.0866, "radius_m": 300}).json()
    assert {s["stop_id"] for s in near} >= {"stop-left"} and "stop-far" not in {s["stop_id"] for s in near}
    assert all(s["distance_m"] <= 300 for s in near)
    assert near == sorted(near, key=lambda s: s["distance_m"])
    assert client.get("/stops", params={"lat": 49.4}).status_code == 422


# ---------------------------------------------------------------- D. affluence
def test_d1_d2_d3_affluence(client):
    zones = {z["zone_id"]: z["affluence"] for z in client.get("/zones").json()}
    assert zones["busy-right"]["tier"] == 3 and zones["busy-right"]["data_status"] == "ok"
    assert zones["calm-left"]["tier"] == 1 and zones["calm-left"]["data_status"] == "ok"
    assert abs(zones["calm-left"]["index"] - 1.0) < 0.01
    assert zones["empty-left"] == {**zones["empty-left"], "tier": 1, "data_status": "no_station", "label": "inconnue"}
    assert zones["stale-right"]["data_status"] == "stale" and zones["stale-right"]["tier"] == 1
    assert zones["new-right"]["data_status"] == "no_history" and zones["new-right"]["tier"] == 1


# ---------------------------------------------------------------- E. passages end to end
def test_e1_auth(client):
    assert client.get("/me").status_code == 401
    assert client.get("/me", headers={"Authorization": "Bearer nope"}).status_code == 401
    assert client.post("/passages", json={"zone_id": "busy-right"}).status_code == 401
    user = new_user(client)
    assert client.get("/me", headers=user).json()["balance"] == 0


def test_e2_full_passage_credits_points(client, admin):
    user = new_user(client)
    p = full_passage(client, admin, user, "busy-right", "tag_right")
    assert p["status"] == "credited"
    assert p["affluence"]["tier"] == 3 and p["transport"]["crossing_bonus"] is False
    assert p["multiplier"] == 3 and p["points"] == 300
    points = client.get("/me/points", headers=user).json()
    assert points["balance"] == 300
    assert points["history"][0]["amount"] == 300 and points["history"][0]["label"] == "Busy Right"
    assert client.get("/me/passages", headers=user).json()[0]["passage_id"] == p["passage_id"]


def test_e3_presence_before_transport(client, admin):
    user = new_user(client)
    pid = open_p(client, user, "calm-left").json()["passage_id"]
    r = client.post(f"/passages/{pid}/presence", json={"qr": qr(client, admin, "calm-left"), **at_zone("calm-left")}, headers=user)
    assert r.status_code == 409 and r.json()["error"] == "transport_required"
    assert client.get("/me", headers=user).json()["balance"] == 0


def test_e4_replayed_tag(client, admin):
    reading = tap(client, admin, "tag_left")
    user = new_user(client)
    p1 = open_p(client, user, "calm-left").json()["passage_id"]
    assert client.post(f"/passages/{p1}/transport", json=reading, headers=user).status_code == 200
    p2 = open_p(client, user, "empty-left").json()["passage_id"]
    r = client.post(f"/passages/{p2}/transport", json=reading, headers=user)
    assert r.status_code == 422 and r.json()["error"] == "tag_replayed"
    bad = {**tap(client, admin, "tag_left"), "signature": "0" * 16}
    r = client.post(f"/passages/{p2}/transport", json=bad, headers=user)
    assert r.status_code == 422 and r.json()["error"] == "tag_invalid"


def test_e5_bad_presence(client, admin, env):
    user = new_user(client)
    pid = open_p(client, user, "calm-left").json()["passage_id"]
    client.post(f"/passages/{pid}/transport", json=tap(client, admin, "tag_left"), headers=user)
    old_code = qr(client, admin, "calm-left")
    env.clock.now = NOW + timedelta(seconds=65)
    r = client.post(f"/passages/{pid}/presence", json={"qr": old_code, **at_zone("calm-left")}, headers=user)
    assert r.json()["error"] == "qr_invalid"
    r = client.post(f"/passages/{pid}/presence", json={"qr": qr(client, admin, "busy-right"), **at_zone("calm-left")}, headers=user)
    assert r.json()["error"] == "qr_wrong_zone"
    r = client.post(f"/passages/{pid}/presence", json={"qr": qr(client, admin, "calm-left"), "lat": 49.4400, "lon": 1.0866}, headers=user)
    assert r.json()["error"] == "out_of_zone"
    assert client.get("/me", headers=user).json()["balance"] == 0


def test_e6_presence_too_long_after_transport(client, admin, env):
    user = new_user(client)
    pid = open_p(client, user, "calm-left").json()["passage_id"]
    client.post(f"/passages/{pid}/transport", json=tap(client, admin, "tag_left"), headers=user)
    env.clock.now = NOW + timedelta(minutes=61)
    r = client.post(f"/passages/{pid}/presence", json={"qr": qr(client, admin, "calm-left"), **at_zone("calm-left")}, headers=user)
    assert r.status_code == 409 and r.json()["error"] == "transport_too_old"


def test_e7_one_credit_per_zone_per_day(client, admin):
    user = new_user(client)
    full_passage(client, admin, user, "calm-left", "tag_left")
    r = open_p(client, user, "calm-left")
    assert r.status_code == 409 and r.json()["error"] == "already_credited_today"


def test_e8_daily_cap(client, admin):
    user = new_user(client)
    for zone in ["calm-left", "empty-left", "new-right"]:
        full_passage(client, admin, user, zone, "tag_left")
    r = open_p(client, user, "stale-right")
    assert r.status_code == 409 and r.json()["error"] == "daily_limit_reached"
    assert client.get("/me", headers=user).json()["balance"] == 120 + 130 + 200  # new-right: x1 + other-bank bonus


def test_e9_other_bank_bonus(client, admin):
    user = new_user(client)
    p = full_passage(client, admin, user, "busy-right", "tag_left")
    assert p["transport"]["crossing_bonus"] is True and p["multiplier"] == 4 and p["points"] == 400


def test_e10_tier_frozen_at_opening(client, admin, env):
    user = new_user(client)
    pid = open_p(client, user, "busy-right").json()["passage_id"]
    env.clock.now = NOW + timedelta(hours=2)  # live data has ended: the zone is no longer busy
    assert client.get("/zones/busy-right").json()["affluence"]["tier"] == 1
    client.post(f"/passages/{pid}/transport", json=tap(client, admin, "tag_right"), headers=user)
    r = client.post(f"/passages/{pid}/presence", json={"qr": qr(client, admin, "busy-right"), **at_zone("busy-right")}, headers=user)
    assert r.status_code == 200 and r.json()["multiplier"] == 3 and r.json()["points"] == 300


def test_e11_open_twice_returns_same_passage(client):
    user = new_user(client)
    first = open_p(client, user, "busy-right")
    second = open_p(client, user, "busy-right")
    assert first.status_code == 201 and second.status_code == 200
    assert first.json()["passage_id"] == second.json()["passage_id"]


def test_e12_no_double_credit(client, admin):
    user = new_user(client)
    p = full_passage(client, admin, user, "calm-left", "tag_left")
    again = client.post(f"/passages/{p['passage_id']}/presence",
                        json={"qr": qr(client, admin, "calm-left"), **at_zone("calm-left")}, headers=user)
    assert again.status_code == 409 and again.json()["error"] == "already_credited"
    assert client.post(f"/passages/{p['passage_id']}/transport", json=tap(client, admin, "tag_left"), headers=user).status_code == 409
    assert client.get("/me", headers=user).json()["balance"] == 120


def test_passage_expires(client, env):
    user = new_user(client)
    pid = open_p(client, user, "calm-left").json()["passage_id"]
    env.clock.now = NOW + timedelta(hours=3, minutes=1)
    assert client.get("/me/passages", headers=user).json()[0]["status"] == "expired"
    reopened = open_p(client, user, "calm-left")
    assert reopened.status_code == 201 and reopened.json()["passage_id"] != pid


def test_other_users_passage_is_hidden(client, admin):
    owner, intruder = new_user(client), new_user(client)
    pid = open_p(client, owner, "calm-left").json()["passage_id"]
    r = client.post(f"/passages/{pid}/transport", json=tap(client, admin, "tag_left"), headers=intruder)
    assert r.status_code == 404


# ---------------------------------------------------------------- F. vouchers
@pytest.fixture
def shop(client, admin):
    m = client.post("/admin/merchants", json={"name": "Épicerie test", "category": "épicerie"}, headers=admin).json()
    offer = client.post("/admin/offers", json={"merchant_id": m["merchant_id"], "title": "Bon de 2 €",
                                               "value_cents": 200, "points_cost": 300}, headers=admin).json()
    return {"key": {"X-Merchant-Key": m["api_key"]}, "offer_id": offer["offer_id"]}


def test_f1_offers(client, shop):
    offers = client.get("/offers").json()
    o = next(o for o in offers if o["offer_id"] == shop["offer_id"])
    assert o["merchant_name"] == "Épicerie test" and o["value_cents"] == 200 and o["points_cost"] == 300


def test_f2_f3_issue_voucher(client, admin, shop):
    user = new_user(client)
    r = client.post("/me/vouchers", json={"offer_id": shop["offer_id"]}, headers=user)
    assert r.status_code == 409 and r.json()["error"] == "insufficient_points"
    full_passage(client, admin, user, "busy-right", "tag_left")  # 400 points
    r = client.post("/me/vouchers", json={"offer_id": shop["offer_id"]}, headers=user)
    assert r.status_code == 201 and len(r.json()["code"]) == 10 and r.json()["status"] == "issued"
    assert client.get("/me", headers=user).json()["balance"] == 100
    assert client.post("/me/vouchers", json={"offer_id": shop["offer_id"]}, headers=user).status_code == 409
    assert client.get("/me", headers=user).json()["balance"] == 100
    assert len(client.get("/me/vouchers", headers=user).json()) == 1


def test_f4_concurrent_vouchers_never_negative(client, admin, shop):
    user = new_user(client)
    full_passage(client, admin, user, "busy-right", "tag_left")  # 400 points: one voucher only
    results = []

    def buy():
        results.append(client.post("/me/vouchers", json={"offer_id": shop["offer_id"]}, headers=user).status_code)

    threads = [threading.Thread(target=buy) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(results) == [201, 409, 409, 409]
    assert client.get("/me", headers=user).json()["balance"] == 100


def test_f5_redeem(client, admin, shop):
    user = new_user(client)
    full_passage(client, admin, user, "busy-right", "tag_left")
    code = client.post("/me/vouchers", json={"offer_id": shop["offer_id"]}, headers=user).json()["code"]
    other = client.post("/admin/merchants", json={"name": "Autre", "category": "café"}, headers=admin).json()
    assert client.post(f"/merchant/vouchers/{code}/redeem", headers={"X-Merchant-Key": other["api_key"]}).status_code == 404
    assert client.post(f"/merchant/vouchers/{code}/redeem", headers={"X-Merchant-Key": "fake"}).status_code == 401
    r = client.post(f"/merchant/vouchers/{code.lower()}/redeem", headers=shop["key"])
    assert r.status_code == 200 and r.json()["status"] == "redeemed"
    r = client.post(f"/merchant/vouchers/{code}/redeem", headers=shop["key"])
    assert r.status_code == 409 and r.json()["error"] == "voucher_already_redeemed"


def test_voucher_expiry(client, admin, shop, env):
    user = new_user(client)
    full_passage(client, admin, user, "busy-right", "tag_left")
    code = client.post("/me/vouchers", json={"offer_id": shop["offer_id"]}, headers=user).json()["code"]
    env.clock.now = NOW + timedelta(days=31)
    assert client.get("/me/vouchers", headers=user).json()[0]["status"] == "expired"
    r = client.post(f"/merchant/vouchers/{code}/redeem", headers=shop["key"])
    assert r.status_code == 409 and r.json()["error"] == "voucher_expired"


# ---------------------------------------------------------------- G3. admin
def test_g3_admin_requires_key(client):
    assert client.get("/admin/zones/busy-right/display-code").status_code == 401
    assert client.get("/admin/zones/busy-right/display-code", headers={"X-Admin-Key": "wrong"}).status_code == 401
    assert client.post(f"/admin/tags/{TAGS['tag_left'][0]}/tap").status_code == 401
    assert client.post("/admin/merchants", json={"name": "x", "category": "y"}).status_code == 401


def test_display_code_matches_proof(client, admin):
    payload = qr(client, admin, "busy-right")
    zone_id, code = proofs.parse_qr(payload)
    assert zone_id == "busy-right" and len(code) == 8
