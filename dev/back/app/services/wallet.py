"""Users, points ledger, voucher offers and vouchers (D20–D23)."""
import uuid
from datetime import datetime, timedelta

import psycopg

from app.domain import security
from app.domain.errors import ApiError
from app.domain.rules import RULES


def create_user(conn: psycopg.Connection, now: datetime) -> tuple[uuid.UUID, str]:
    user_id, token = uuid.uuid4(), security.new_token()
    conn.execute("INSERT INTO users (user_id, token_hash, created_at) VALUES (%s, %s, %s)",
                 (user_id, security.token_hash(token), now))
    return user_id, token


def user_from_token(conn: psycopg.Connection, token: str) -> uuid.UUID | None:
    row = conn.execute("SELECT user_id FROM users WHERE token_hash = %s", (security.token_hash(token),)).fetchone()
    return row["user_id"] if row else None


def merchant_from_key(conn: psycopg.Connection, key: str) -> dict | None:
    return conn.execute("SELECT merchant_id, name FROM merchants WHERE api_key_hash = %s AND active",
                        (security.token_hash(key),)).fetchone()


def balance(conn: psycopg.Connection, user_id: uuid.UUID) -> int:
    return conn.execute("SELECT COALESCE(SUM(amount), 0)::int AS b FROM points_ledger WHERE user_id = %s",
                        (user_id,)).fetchone()["b"]


def history(conn: psycopg.Connection, user_id: uuid.UUID, limit: int = 100) -> list[dict]:
    return conn.execute(
        """SELECT l.entry_id, l.amount, l.reason, l.created_at, l.passage_id, l.voucher_id,
                  COALESCE(z.name, o.title) AS label, p.multiplier
           FROM points_ledger l
           LEFT JOIN passages p ON p.passage_id = l.passage_id
           LEFT JOIN zones z ON z.zone_id = p.zone_id
           LEFT JOIN vouchers v ON v.voucher_id = l.voucher_id
           LEFT JOIN voucher_offers o ON o.offer_id = v.offer_id
           WHERE l.user_id = %s ORDER BY l.created_at DESC, l.entry_id DESC LIMIT %s""",
        (user_id, limit),
    ).fetchall()


OFFER_SQL = """
SELECT o.offer_id, o.title, o.value_cents, o.points_cost, o.active,
       m.merchant_id, m.name AS merchant_name, m.category, m.address, m.lat, m.lon
FROM voucher_offers o JOIN merchants m USING (merchant_id)
"""


def list_offers(conn: psycopg.Connection) -> list[dict]:
    return conn.execute(OFFER_SQL + " WHERE o.active AND m.active ORDER BY o.points_cost, o.title").fetchall()


VOUCHER_SQL = """
SELECT v.voucher_id, v.code, v.status, v.issued_at, v.expires_at, v.redeemed_at,
       o.offer_id, o.title, o.value_cents, o.points_cost, m.merchant_id, m.name AS merchant_name
FROM vouchers v JOIN voucher_offers o USING (offer_id) JOIN merchants m USING (merchant_id)
"""


def public_voucher(v: dict, now: datetime) -> dict:
    status = "expired" if v["status"] == "issued" and v["expires_at"] <= now else v["status"]
    return {**v, "status": status}


def issue_voucher(conn: psycopg.Connection, user_id: uuid.UUID, offer_id: uuid.UUID, now: datetime) -> dict:
    conn.execute("SELECT 1 FROM users WHERE user_id = %s FOR UPDATE", (user_id,))  # D21: serialises debits
    offer = conn.execute(OFFER_SQL + " WHERE o.offer_id = %s AND o.active AND m.active", (offer_id,)).fetchone()
    if offer is None:
        raise ApiError(404, "offer_not_found", "Offre introuvable.")
    if balance(conn, user_id) < offer["points_cost"]:
        raise ApiError(409, "insufficient_points", "Vous n'avez pas assez de points pour ce bon.")
    voucher_id = uuid.uuid4()
    for _ in range(5):
        code = security.new_voucher_code()
        inserted = conn.execute(
            """INSERT INTO vouchers (voucher_id, user_id, offer_id, code, status, issued_at, expires_at)
               VALUES (%s, %s, %s, %s, 'issued', %s, %s) ON CONFLICT (code) DO NOTHING RETURNING voucher_id""",
            (voucher_id, user_id, offer_id, code, now, now + timedelta(days=RULES.voucher_validity_days)),
        ).fetchone()
        if inserted:
            break
    else:
        raise ApiError(500, "voucher_code_collision", "Impossible de générer un code, réessayez.")
    conn.execute(
        "INSERT INTO points_ledger (user_id, amount, reason, voucher_id, created_at) VALUES (%s, %s, 'voucher', %s, %s)",
        (user_id, -offer["points_cost"], voucher_id, now),
    )
    return public_voucher(conn.execute(VOUCHER_SQL + " WHERE v.voucher_id = %s", (voucher_id,)).fetchone(), now)


def list_vouchers(conn: psycopg.Connection, user_id: uuid.UUID, now: datetime) -> list[dict]:
    rows = conn.execute(VOUCHER_SQL + " WHERE v.user_id = %s ORDER BY v.issued_at DESC", (user_id,)).fetchall()
    return [public_voucher(r, now) for r in rows]


def redeem_voucher(conn: psycopg.Connection, merchant_id: uuid.UUID, code: str, now: datetime) -> dict:
    v = conn.execute(VOUCHER_SQL + " WHERE v.code = %s FOR UPDATE OF v", (code.upper(),)).fetchone()
    if v is None or v["merchant_id"] != merchant_id:  # never reveal another merchant's vouchers
        raise ApiError(404, "voucher_not_found", "Bon introuvable pour ce commerce.")
    if v["status"] == "redeemed":
        raise ApiError(409, "voucher_already_redeemed", "Ce bon a déjà été utilisé.")
    if v["expires_at"] <= now:
        raise ApiError(409, "voucher_expired", "Ce bon a expiré.")
    conn.execute("UPDATE vouchers SET status = 'redeemed', redeemed_at = %s WHERE voucher_id = %s", (now, v["voucher_id"]))
    return public_voucher(conn.execute(VOUCHER_SQL + " WHERE v.voucher_id = %s", (v["voucher_id"],)).fetchone(), now)


def create_merchant(conn: psycopg.Connection, name: str, category: str, address: str | None,
                    lat: float | None, lon: float | None) -> tuple[uuid.UUID, str]:
    merchant_id, key = uuid.uuid4(), security.new_token()
    conn.execute(
        """INSERT INTO merchants (merchant_id, name, category, address, lat, lon, api_key_hash)
           VALUES (%s, %s, %s, %s, %s, %s, %s)""",
        (merchant_id, name, category, address, lat, lon, security.token_hash(key)),
    )
    return merchant_id, key


def create_offer(conn: psycopg.Connection, merchant_id: uuid.UUID, title: str, value_cents: int, points_cost: int) -> uuid.UUID:
    if conn.execute("SELECT 1 FROM merchants WHERE merchant_id = %s", (merchant_id,)).fetchone() is None:
        raise ApiError(404, "merchant_not_found", "Commerce introuvable.")
    offer_id = uuid.uuid4()
    conn.execute(
        "INSERT INTO voucher_offers (offer_id, merchant_id, title, value_cents, points_cost) VALUES (%s, %s, %s, %s, %s)",
        (offer_id, merchant_id, title, value_cents, points_cost),
    )
    return offer_id
