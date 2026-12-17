"""Prepares one PostgreSQL database for the two pipelines and the API (D31). Replayable.

    python -m app.setup_db --admin-url URL --env-out FILE [--database riveo] [--pipeline-schemas]

URL is a role allowed to create databases and roles (local `postgres`, Coolify `postgres`, Neon owner).
FILE (outside the repository) receives one connection URL per role, to hand out privately:

    METROPOLE_URI  etl_metropole  fil rouge + Axel: public, transport, realtime, simulation, analytics  -> their PG_DSN
    VELO_URI       etl_velo       Pena's pipeline, schema velo (its unqualified tables land there)     -> her VELO_PG_DSN
    OWNER_URI      riveo_owner    Riveo migrations, seed and sync, schema riveo
    DATABASE_URL   riveo_api      the API: writes riveo, reads every pipeline schema

Each pipeline believes it has its own database; the API can still join stations, events and stops.
--pipeline-schemas also creates the pipelines' tables from pipelines/*.sql (empty), for tests or a quick start.
Passwords are generated on each run: rerunning rotates them, so redistribute FILE.
"""
import argparse
import os
import secrets
import sys
from pathlib import Path
from urllib.parse import quote, urlsplit, urlunsplit

import psycopg
from psycopg import sql

from app.migrate import migrate

PIPELINES = Path(__file__).resolve().parents[1] / "pipelines"
ROLES = ("etl_metropole", "etl_velo", "riveo_owner", "riveo_api")
METROPOLE_SCHEMAS = ("public", "transport", "realtime", "simulation", "analytics")


def with_credentials(url: str, user: str, password: str, database: str) -> str:
    u = urlsplit(url)
    host = u.hostname + (f":{u.port}" if u.port else "")
    return urlunsplit((u.scheme, f"{quote(user)}:{quote(password, safe='')}@{host}", f"/{database}", u.query, ""))


def run_sql_file(url: str, path: Path) -> None:
    # pg_dump files carry psql meta-commands (\restrict ...): drop them, keep the SQL.
    text = "\n".join(line for line in path.read_text(encoding="utf-8").splitlines() if not line.startswith("\\"))
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute(text)


def setup(admin_url: str, database: str = "riveo", prefix: str = "", drop: bool = False,
          pipeline_schemas: bool = False) -> dict[str, str]:
    names = {r: prefix + r for r in ROLES}
    passwords = {r: secrets.token_urlsafe(24) for r in ROLES}
    with psycopg.connect(admin_url, autocommit=True) as conn:
        if drop:
            conn.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(database)))
        if not conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (database,)).fetchone():
            conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(database)))
        for r, name in names.items():
            exists = conn.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (name,)).fetchone()
            verb = "ALTER" if exists else "CREATE"
            conn.execute(sql.SQL(verb + " ROLE {} LOGIN PASSWORD {}").format(
                sql.Identifier(name), sql.Literal(passwords[r])))
            # PostgreSQL 16+ (Neon): ALTER DEFAULT PRIVILEGES FOR ROLE x needs membership in x.
            if not conn.execute("SELECT pg_has_role(current_user, %s, 'SET')", (name,)).fetchone()[0]:
                conn.execute(sql.SQL("GRANT {} TO CURRENT_USER").format(sql.Identifier(name)))
    db_admin = with_credentials(admin_url, urlsplit(admin_url).username, urlsplit(admin_url).password or "", database)
    me, velo, owner, api = (names[r] for r in ROLES)
    with psycopg.connect(db_admin, autocommit=True) as conn:
        def q(statement: str, *idents: str) -> None:
            conn.execute(sql.SQL(statement).format(*(sql.Identifier(i) for i in idents)))

        q("GRANT CONNECT, TEMP ON DATABASE {} TO {}, {}, {}, {}", database, me, velo, owner, api)
        q("GRANT CREATE ON DATABASE {} TO {}", database, me)  # Axel's dump creates its schemas
        q("GRANT USAGE, CREATE ON SCHEMA public TO {}", me)
        q("CREATE SCHEMA IF NOT EXISTS velo AUTHORIZATION {}", velo)
        q("CREATE SCHEMA IF NOT EXISTS riveo AUTHORIZATION {}", owner)
        q("ALTER ROLE {} IN DATABASE {} SET search_path = velo", velo, database)
        q("ALTER ROLE {} IN DATABASE {} SET search_path = riveo", owner, database)
        q("ALTER ROLE {} IN DATABASE {} SET search_path = riveo", api, database)
        for reader in (owner, api):
            # Present and future pipeline objects are readable, never writable, by Riveo (D24).
            q("ALTER DEFAULT PRIVILEGES FOR ROLE {} GRANT USAGE ON SCHEMAS TO {}", me, reader)
            for creator in (me, velo):
                q("ALTER DEFAULT PRIVILEGES FOR ROLE {} GRANT SELECT ON TABLES TO {}", creator, reader)
                q("ALTER DEFAULT PRIVILEGES FOR ROLE {} GRANT EXECUTE ON FUNCTIONS TO {}", creator, reader)
            q("ALTER DEFAULT PRIVILEGES FOR ROLE {} IN SCHEMA riveo GRANT USAGE, SELECT ON SEQUENCES TO {}", owner, api)
        q("ALTER DEFAULT PRIVILEGES FOR ROLE {} IN SCHEMA riveo GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO {}", owner, api)
        q("ALTER DEFAULT PRIVILEGES FOR ROLE {} IN SCHEMA riveo GRANT EXECUTE ON FUNCTIONS TO {}", owner, api)
        q("GRANT USAGE ON SCHEMA riveo TO {}", api)

    urls = {
        "METROPOLE_URI": with_credentials(admin_url, me, passwords["etl_metropole"], database),
        "VELO_URI": with_credentials(admin_url, velo, passwords["etl_velo"], database),
        "OWNER_URI": with_credentials(admin_url, owner, passwords["riveo_owner"], database),
        "DATABASE_URL": with_credentials(admin_url, api, passwords["riveo_api"], database),
    }
    if pipeline_schemas:
        # Replayable: a pipeline's tables are created only once (its dump has no IF NOT EXISTS).
        with psycopg.connect(db_admin) as conn:
            has_velo, has_metropole = conn.execute(
                "SELECT to_regclass('velo.lovelo_stations') IS NOT NULL, to_regclass('public.venues') IS NOT NULL").fetchone()
        if not has_velo:
            run_sql_file(urls["VELO_URI"], PIPELINES / "velo_01_schema.sql")
            run_sql_file(urls["VELO_URI"], PIPELINES / "velo_02_vues.sql")
        if not has_metropole:
            run_sql_file(urls["METROPOLE_URI"], PIPELINES / "metropole_schema.sql")
    migrate(urls["OWNER_URI"], verbose=False)
    grant_existing(db_admin, names)
    return urls


def grant_existing(db_admin: str, names: dict[str, str]) -> None:
    """Objects created before the default privileges (or by another role) become readable too."""
    with psycopg.connect(db_admin, autocommit=True) as conn:
        schemas = [r[0] for r in conn.execute(
            "SELECT nspname FROM pg_namespace WHERE nspname = ANY(%s)", (["velo", *METROPOLE_SCHEMAS],))]
        for reader in (names["riveo_owner"], names["riveo_api"]):
            for s in schemas:
                conn.execute(sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(sql.Identifier(s), sql.Identifier(reader)))
                conn.execute(sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA {} TO {}").format(sql.Identifier(s), sql.Identifier(reader)))
        conn.execute(sql.SQL("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA riveo TO {}").format(
            sql.Identifier(names["riveo_api"])))
        conn.execute(sql.SQL("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA riveo TO {}").format(
            sql.Identifier(names["riveo_api"])))


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--admin-url", default=os.getenv("ADMIN_URL"), help="rôle administrateur (ou variable ADMIN_URL)")
    p.add_argument("--database", default="riveo")
    p.add_argument("--env-out", help="fichier HORS du dépôt qui reçoit les adresses")
    p.add_argument("--pipeline-schemas", action="store_true", help="crée aussi les tables vides des pipelines")
    p.add_argument("--grant-only", action="store_true", help="redonne seulement les droits de lecture (après un chargement)")
    a = p.parse_args()
    if not a.admin_url:
        sys.exit("--admin-url ou ADMIN_URL requis.")
    if not a.grant_only and not a.env_out:
        sys.exit("--env-out requis.")
    if a.grant_only:
        u = urlsplit(a.admin_url)
        grant_existing(with_credentials(a.admin_url, u.username, u.password or "", a.database), {r: r for r in ROLES})
        print("droits de lecture redonnés")
        return
    out = Path(a.env_out).resolve()
    if Path(__file__).resolve().parents[3] in out.parents:
        sys.exit("Le fichier des adresses doit être HORS du dépôt (règle : secrets dans .secrets/).")
    urls = setup(a.admin_url, a.database, pipeline_schemas=a.pipeline_schemas)
    lines = [f"{k}={v}" for k, v in urls.items()]
    lines += [f"RIVEO_ADMIN_KEY={secrets.token_urlsafe(24)}", f"ADMIN_URL={a.admin_url}"]
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"base « {a.database} » prête ; adresses écrites dans {out}")


if __name__ == "__main__":
    main()
