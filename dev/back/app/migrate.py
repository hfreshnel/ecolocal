"""Applies migrations/*.sql in order, once each, with the owner role.

    python -m app.migrate            # uses OWNER_URI (falls back to DATABASE_URL)
"""
import hashlib
import os
import sys
from pathlib import Path

import psycopg

from app.config import get_settings

MIGRATIONS = Path(__file__).resolve().parents[1] / "migrations"


def migrate(url: str, verbose: bool = True) -> list[str]:
    applied_now = []
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS schema_migrations (
                            filename TEXT PRIMARY KEY, checksum TEXT NOT NULL,
                            applied_at TIMESTAMPTZ NOT NULL DEFAULT now())""")
        done = {r[0]: r[1] for r in conn.execute("SELECT filename, checksum FROM schema_migrations")}
        for path in sorted(MIGRATIONS.glob("*.sql")):
            sql = path.read_text(encoding="utf-8")
            checksum = hashlib.sha256(sql.encode()).hexdigest()
            if path.name in done:
                if done[path.name] != checksum:
                    raise SystemExit(f"{path.name} a changé après application : créez une nouvelle migration.")
                continue
            with conn.transaction():
                conn.execute(sql)
                conn.execute("INSERT INTO schema_migrations (filename, checksum) VALUES (%s, %s)", (path.name, checksum))
            applied_now.append(path.name)
            if verbose:
                print(f"appliquée : {path.name}")
    if verbose and not applied_now:
        print("base à jour, aucune migration à appliquer")
    return applied_now


if __name__ == "__main__":
    get_settings()  # loads RIVEO_ENV_FILE
    url = os.getenv("OWNER_URI") or os.getenv("DATABASE_URL")
    if not url:
        sys.exit("OWNER_URI ou DATABASE_URL manquant (voir README).")
    migrate(url)
