"""Passage lifecycle: open, transport proof, presence proof, credit (docs/DECISIONS.md D4–D19)."""
import uuid
from datetime import datetime, timedelta

import psycopg

from app.data import catalog
from app.data.affluence import zone_affluence
from app.domain import geo, proofs
from app.domain.clock import PARIS
from app.domain.errors import ApiError
from app.domain.rules import RULES, multiplier

PASSAGE_SQL = """
SELECT p.*, z.name AS zone_name, z.bank AS zone_bank, z.lat AS zone_lat, z.lon AS zone_lon,
       z.radius_m AS zone_radius_m
FROM passages p JOIN zones z USING (zone_id)
"""


def _ttl() -> timedelta:
    return timedelta(hours=RULES.passage_ttl_hours)


def _is_expired(p: dict, now: datetime) -> bool:
    return p["status"] == "expired" or (p["status"] in ("open", "transport_ok") and p["opened_at"] < now - _ttl())


def to_public(p: dict, now: datetime) -> dict:
    status = "expired" if _is_expired(p, now) else p["status"]
    current_multiplier = p["multiplier"] if p["multiplier"] is not None else p["affluence_tier"]
    return {
        "passage_id": str(p["passage_id"]),
        "zone_id": p["zone_id"],
        "zone_name": p["zone_name"],
        "status": status,
        "local_day": p["local_day"].isoformat(),
        "opened_at": p["opened_at"],
        "expires_at": p["opened_at"] + _ttl(),
        "base_points": p["base_points"],
        "affluence": {"index": None if p["affluence_index"] is None else float(p["affluence_index"]),
                      "tier": p["affluence_tier"]},
        "transport": None if p["transport_at"] is None else {
            "at": p["transport_at"], "stop_kind": p["transport_stop_kind"], "stop_id": p["transport_stop_id"],
            "crossing_bonus": p["crossing_bonus"],
        },
        "multiplier": current_multiplier,
        "points": p["credited_points"] if p["credited_points"] is not None else p["base_points"] * current_multiplier,
        "presence_at": p["presence_at"],
        "credited_at": p["credited_at"],
    }


def _lock_user(conn: psycopg.Connection, user_id: uuid.UUID) -> None:
    conn.execute("SELECT 1 FROM users WHERE user_id = %s FOR UPDATE", (user_id,))


def _check_daily_limits(conn: psycopg.Connection, user_id: uuid.UUID, zone_id: str, day) -> None:
    row = conn.execute(
        """SELECT COUNT(*) AS n, COUNT(*) FILTER (WHERE zone_id = %s) AS same_zone
           FROM passages WHERE user_id = %s AND local_day = %s AND status = 'credited'""",
        (zone_id, user_id, day),
    ).fetchone()
    if row["same_zone"]:
        raise ApiError(409, "already_credited_today", "Vous avez déjà gagné des points dans cette zone aujourd'hui.")
    if row["n"] >= RULES.max_credited_per_day:
        raise ApiError(409, "daily_limit_reached",
                       f"Limite de {RULES.max_credited_per_day} passages crédités par jour atteinte.")


def _get_locked(conn: psycopg.Connection, user_id: uuid.UUID, passage_id: uuid.UUID) -> dict:
    p = conn.execute(PASSAGE_SQL + " WHERE p.passage_id = %s AND p.user_id = %s FOR UPDATE OF p",
                     (passage_id, user_id)).fetchone()
    if p is None:
        raise ApiError(404, "passage_not_found", "Passage introuvable.")
    return p


def _get(conn: psycopg.Connection, passage_id: uuid.UUID) -> dict:
    return conn.execute(PASSAGE_SQL + " WHERE p.passage_id = %s", (passage_id,)).fetchone()


def open_passage(conn: psycopg.Connection, user_id: uuid.UUID, zone_id: str, now: datetime) -> tuple[dict, bool]:
    zone = catalog.get_zone(conn, zone_id)
    if zone is None:
        raise ApiError(404, "zone_not_found", "Zone introuvable.")
    _lock_user(conn, user_id)
    conn.execute(
        """UPDATE passages SET status = 'expired'
           WHERE user_id = %s AND status IN ('open', 'transport_ok') AND opened_at < %s""",
        (user_id, now - _ttl()),
    )
    day = now.astimezone(PARIS).date()
    _check_daily_limits(conn, user_id, zone_id, day)
    existing = conn.execute(
        "SELECT passage_id FROM passages WHERE user_id = %s AND zone_id = %s AND status IN ('open', 'transport_ok')",
        (user_id, zone_id),
    ).fetchone()
    if existing:  # D19
        return to_public(_get(conn, existing["passage_id"]), now), False
    affluence = zone_affluence(conn, now, [zone_id])[zone_id]  # D14: tier frozen now
    passage_id = uuid.uuid4()
    conn.execute(
        """INSERT INTO passages (passage_id, user_id, zone_id, status, local_day, opened_at, base_points,
                                 affluence_index, affluence_tier)
           VALUES (%s, %s, %s, 'open', %s, %s, %s, %s, %s)""",
        (passage_id, user_id, zone_id, day, now, zone["base_points"], affluence.index, affluence.tier),
    )
    return to_public(_get(conn, passage_id), now), True


def _refuse_if_closed(p: dict, now: datetime) -> None:
    if p["status"] == "credited":
        raise ApiError(409, "already_credited", "Ce passage a déjà été crédité.")
    if _is_expired(p, now):
        raise ApiError(409, "passage_expired", "Ce passage a expiré. Ouvrez-en un nouveau.")


def validate_transport(conn: psycopg.Connection, user_id: uuid.UUID, passage_id: uuid.UUID,
                       tag_id: str, counter: int, signature: str, now: datetime) -> dict:
    p = _get_locked(conn, user_id, passage_id)
    _refuse_if_closed(p, now)
    if p["status"] == "transport_ok":
        raise ApiError(409, "transport_already_validated", "Le transport de ce passage est déjà validé.")
    tag = conn.execute("SELECT * FROM nfc_tags WHERE tag_id = %s FOR UPDATE", (tag_id.upper(),)).fetchone()
    if tag is None or not tag["active"] or not proofs.tag_signature_is_valid(bytes(tag["aes_key"]), tag["tag_id"], counter, signature):
        raise ApiError(422, "tag_invalid", "Ce badge n'est pas reconnu.")
    if counter <= tag["last_counter"]:  # D5: a replayed reading is refused
        raise ApiError(422, "tag_replayed", "Cette lecture du badge a déjà servi.")
    stop = catalog.get_stop_location(conn, tag["stop_kind"], tag["stop_id"])
    if stop is None:
        raise ApiError(422, "tag_invalid", "Ce badge n'est rattaché à aucun arrêt.")
    crossing = geo.bank_of(stop["lat"], stop["lon"]) != p["zone_bank"]  # D13
    conn.execute("UPDATE nfc_tags SET last_counter = %s WHERE tag_id = %s", (counter, tag["tag_id"]))
    conn.execute(
        """UPDATE passages SET status = 'transport_ok', transport_at = %s, transport_tag_id = %s,
                  transport_stop_kind = %s, transport_stop_id = %s, crossing_bonus = %s, multiplier = %s
           WHERE passage_id = %s""",
        (now, tag["tag_id"], tag["stop_kind"], tag["stop_id"], crossing,
         multiplier(p["affluence_tier"], crossing), passage_id),
    )
    return to_public(_get(conn, passage_id), now)


def validate_presence(conn: psycopg.Connection, user_id: uuid.UUID, passage_id: uuid.UUID,
                      qr: str, lat: float, lon: float, now: datetime) -> dict:
    _lock_user(conn, user_id)
    p = _get_locked(conn, user_id, passage_id)
    _refuse_if_closed(p, now)
    if p["status"] != "transport_ok":  # D4
        raise ApiError(409, "transport_required", "Validez d'abord votre transport avec le badge.")
    if now - p["transport_at"] > timedelta(minutes=RULES.transport_to_presence_max_min):
        raise ApiError(409, "transport_too_old",
                       f"Votre validation de transport date de plus de {RULES.transport_to_presence_max_min} minutes.")
    parsed = proofs.parse_qr(qr)
    if parsed is None:
        raise ApiError(422, "qr_invalid", "Ce QR code n'est pas un code Riveo.")
    qr_zone, code = parsed
    if qr_zone != p["zone_id"]:
        raise ApiError(422, "qr_wrong_zone", "Ce QR code appartient à une autre zone.")
    zone = catalog.get_zone(conn, p["zone_id"], with_secret=True)
    if not proofs.qr_is_valid(bytes(zone["qr_secret"]), p["zone_id"], code, now):
        raise ApiError(422, "qr_invalid", "Ce QR code a expiré. Scannez le code affiché maintenant.")
    distance = geo.distance_m(lat, lon, p["zone_lat"], p["zone_lon"])
    if distance > p["zone_radius_m"] + RULES.gps_tolerance_m:
        raise ApiError(422, "out_of_zone", "Votre position n'est pas dans la zone.")
    _check_daily_limits(conn, user_id, p["zone_id"], p["local_day"])
    points = p["base_points"] * p["multiplier"]
    conn.execute(
        """UPDATE passages SET status = 'credited', presence_at = %s, presence_distance_m = %s,
                  credited_points = %s, credited_at = %s WHERE passage_id = %s""",
        (now, distance, points, now, passage_id),
    )
    conn.execute(
        "INSERT INTO points_ledger (user_id, amount, reason, passage_id, created_at) VALUES (%s, %s, 'passage', %s, %s)",
        (user_id, points, passage_id, now),
    )
    return to_public(_get(conn, passage_id), now)


def list_passages(conn: psycopg.Connection, user_id: uuid.UUID, now: datetime, limit: int = 100) -> list[dict]:
    rows = conn.execute(PASSAGE_SQL + " WHERE p.user_id = %s ORDER BY p.opened_at DESC LIMIT %s", (user_id, limit)).fetchall()
    return [to_public(r, now) for r in rows]
