"""D32: the /setup/ page plugs the API into any prepared database; app.bootstrap prepares one in one command."""
import os
from urllib.parse import urlsplit

import psycopg
import pytest

from app import bootstrap, config
from app.data import dbconfig
from tests.conftest import Env, _admin_url


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setenv("RIVEO_STATE_DIR", str(tmp_path))
    dbconfig.forget()
    yield tmp_path
    dbconfig.forget()


def test_s1_database_routes_need_the_admin_key(client, state):
    assert client.get("/admin/database").status_code == 401
    assert client.put("/admin/database", json={"url": "postgresql://x@y/z"}).status_code == 401
    assert client.delete("/admin/database").status_code == 401


def test_s2_current_database_is_described_without_password(client, admin, state, env: Env):
    r = client.get("/admin/database", headers=admin)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["origin"] == "environment" and body["reachable"] and body["riveo_ready"]
    assert body["zones"] > 0 and body["user"] == urlsplit(env.app_uri).username
    assert urlsplit(env.app_uri).password not in r.text


def test_s3_bad_addresses_are_refused_and_nothing_is_saved(client, admin, state, env: Env):
    r = client.put("/admin/database", json={"url": "mysql://u:p@h/db"}, headers=admin)
    assert r.status_code == 422 and r.json()["error"] == "invalid_database_url"

    u = urlsplit(env.app_uri)
    unreachable = env.app_uri.replace(f"{u.hostname}:{u.port}", "127.0.0.1:1")
    r = client.put("/admin/database", json={"url": unreachable}, headers=admin)
    assert r.status_code == 422 and r.json()["error"] == "database_unreachable"
    assert u.password not in r.text

    # The vélo pipeline role reaches the base but cannot write Riveo: refused.
    r = client.put("/admin/database", json={"url": env.velo_uri}, headers=admin)
    assert r.status_code == 422 and r.json()["error"] == "database_not_ready"
    assert not dbconfig.state_file().exists()


def test_s4_saved_address_wins_without_restart_then_is_forgotten(client, admin, state, env: Env, monkeypatch):
    monkeypatch.delenv("DATABASE_URL")
    config.get_settings.cache_clear()
    try:
        r = client.get("/zones")
        assert r.status_code == 503 and r.json()["error"] == "database_not_configured"

        r = client.put("/admin/database", json={"url": f"  {env.app_uri} "}, headers=admin)
        assert r.status_code == 200, r.text
        assert r.json()["origin"] == "page" and dbconfig.state_file().exists()
        assert client.get("/zones").status_code == 200
        assert client.get("/health/db").json()["status"] == "ok"

        r = client.delete("/admin/database", headers=admin)
        assert r.status_code == 200 and r.json()["origin"] == "none"
        assert not dbconfig.state_file().exists()
        assert client.get("/zones").status_code == 503
    finally:
        os.environ["DATABASE_URL"] = env.app_uri
        config.get_settings.cache_clear()


def test_s5_setup_page_is_served(client):
    r = client.get("/setup/", follow_redirects=True)
    assert r.status_code == 200 and "Base de données de l'API" in r.text


def test_s6_bootstrap_prepares_and_fills_a_base_the_page_accepts(client, admin, state, tmp_path, env: Env):
    """setup + riveo steps on a fresh database (pipelines are network-bound and tested in their own repos)."""
    out = tmp_path / "secrets" / "boot.env"
    with psycopg.connect(_admin_url(), autocommit=True) as conn:
        conn.execute("DROP DATABASE IF EXISTS riveo_boot_test WITH (FORCE)")
    bootstrap.main(["--admin-url", _admin_url(), "--env-out", str(out), "--database", "riveo_boot_test",
                    "--role-prefix", "boot_", "--steps", "setup,riveo"])
    urls = bootstrap.read_env(out)
    assert set(bootstrap.KEYS) <= set(urls) and urlsplit(urls["DATABASE_URL"]).username == "boot_riveo_api"
    with psycopg.connect(urls["OWNER_URI"]) as conn:
        assert conn.execute("SELECT COUNT(*) FROM zones").fetchone()[0] > 0
        assert conn.execute("SELECT COUNT(*) FROM nfc_tags").fetchone()[0] > 0

    r = client.put("/admin/database", json={"url": urls["DATABASE_URL"]}, headers=admin)
    assert r.status_code == 200, r.text
    assert r.json()["database"] == "riveo_boot_test" and client.get("/zones").status_code == 200

    # Replaying the bootstrap keeps the admin key and stays valid.
    key = urls["RIVEO_ADMIN_KEY"]
    bootstrap.main(["--admin-url", _admin_url(), "--env-out", str(out), "--database", "riveo_boot_test",
                    "--role-prefix", "boot_", "--steps", "setup,riveo"])
    assert bootstrap.read_env(out)["RIVEO_ADMIN_KEY"] == key
