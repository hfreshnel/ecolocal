"""One connection per request through the Neon pooler: nothing keeps the database awake (D27)."""
from collections.abc import Iterator

import psycopg
from psycopg.rows import dict_row

from app.data import dbconfig
from app.domain.errors import ApiError


def connect(url: str) -> psycopg.Connection:
    # prepare_threshold=None: server-side prepared statements do not survive a transaction pooler.
    return psycopg.connect(url, row_factory=dict_row, prepare_threshold=None, connect_timeout=15)


def get_conn() -> Iterator[psycopg.Connection]:
    url = dbconfig.current_url()
    if not url:
        raise ApiError(503, "database_not_configured", "La base de données n'est pas configurée : ouvrez /setup/.")
    conn = connect(url)
    try:
        yield conn
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()
