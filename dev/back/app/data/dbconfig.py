"""Which database the API uses (D32). The address saved from the /setup/ page wins over DATABASE_URL.

The address lives in a file of RIVEO_STATE_DIR (a persistent volume on the server), never in the repository.
Each request reads it again (cheap: cached by modification time), so a change applies without a restart.
"""
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

import psycopg

from app.config import get_settings

_cache: dict = {"mtime": None, "url": None}


def state_file() -> Path:
    default = Path(__file__).resolve().parents[2] / "state"
    return Path(os.getenv("RIVEO_STATE_DIR") or default) / "database.json"


def _saved_url() -> str | None:
    path = state_file()
    try:
        mtime = path.stat().st_mtime_ns
    except FileNotFoundError:
        return None
    if _cache["mtime"] != mtime:
        _cache["url"] = json.loads(path.read_text(encoding="utf-8")).get("url")
        _cache["mtime"] = mtime
    return _cache["url"]


def current() -> tuple[str | None, str]:
    """(address, origin): origin is page, environment or none."""
    saved = _saved_url()
    if saved:
        return saved, "page"
    env = get_settings().database_url
    return (env, "environment") if env else (None, "none")


def current_url() -> str | None:
    return current()[0]


def save(url: str) -> None:
    path = state_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"url": url}), encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    tmp.replace(path)


def forget() -> None:
    state_file().unlink(missing_ok=True)
    _cache["mtime"] = None


def describe(url: str | None) -> dict:
    """What can be shown of an address: never the password."""
    if not url:
        return {"host": None, "port": None, "database": None, "user": None}
    u = urlsplit(url)
    return {"host": u.hostname, "port": u.port or 5432, "database": u.path.lstrip("/") or None, "user": u.username}


def valid_scheme(url: str) -> bool:
    u = urlsplit(url)
    return u.scheme in ("postgres", "postgresql") and bool(u.hostname) and bool(u.path.lstrip("/"))


def probe(url: str) -> dict:
    """Connects with the given address and says what the API would find. Raises psycopg.Error if unreachable."""
    with psycopg.connect(url, connect_timeout=10, prepare_threshold=None) as conn:
        # A role without USAGE on riveo must not raise: the CASE checks the schema before looking inside it.
        user, database, version, has_riveo = conn.execute(
            """SELECT current_user, current_database(), current_setting('server_version'),
                      CASE WHEN EXISTS (SELECT 1 FROM pg_namespace WHERE nspname = 'riveo')
                            AND has_schema_privilege('riveo', 'USAGE')
                           THEN to_regclass('riveo.zones') IS NOT NULL ELSE false END""").fetchone()
        can_read = has_riveo and conn.execute(
            "SELECT has_table_privilege('riveo.zones', 'SELECT') AND has_table_privilege('riveo.passages', 'INSERT')"
        ).fetchone()[0]
        zones = conn.execute("SELECT COUNT(*) FROM riveo.zones").fetchone()[0] if can_read else None
    return {"user": user, "database": database, "server_version": version, "riveo_ready": bool(has_riveo and can_read),
            "zones": zones}
