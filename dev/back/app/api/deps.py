import hmac
import uuid

import psycopg
from fastapi import Depends, Header

from app.config import get_settings
from app.data.db import get_conn
from app.domain.errors import ApiError
from app.services import wallet


def _bearer(authorization: str | None) -> str | None:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip() or None
    return None


def current_user(authorization: str | None = Header(default=None),
                 conn: psycopg.Connection = Depends(get_conn)) -> uuid.UUID:
    token = _bearer(authorization)
    user_id = wallet.user_from_token(conn, token) if token else None
    if user_id is None:
        raise ApiError(401, "unauthorized", "Jeton manquant ou invalide.")
    return user_id


def current_merchant(x_merchant_key: str | None = Header(default=None),
                     conn: psycopg.Connection = Depends(get_conn)) -> dict:
    merchant = wallet.merchant_from_key(conn, x_merchant_key) if x_merchant_key else None
    if merchant is None:
        raise ApiError(401, "unauthorized", "Clé commerce manquante ou invalide.")
    return merchant


def require_admin(x_admin_key: str | None = Header(default=None)) -> None:
    expected = get_settings().admin_key
    if not expected or not x_admin_key or not hmac.compare_digest(expected, x_admin_key):
        raise ApiError(401, "unauthorized", "Clé d'administration manquante ou invalide.")
