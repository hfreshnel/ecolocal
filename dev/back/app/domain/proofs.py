"""Presence (rotating QR, D6) and transport (signed NFC tag, D5) proofs. Pure functions."""
import base64
import hashlib
import hmac
from datetime import datetime

from cryptography.hazmat.primitives import cmac
from cryptography.hazmat.primitives.ciphers import algorithms

from app.domain.rules import RULES, Rules

QR_PREFIX = "riveo:zone:"


def qr_window(at: datetime, rules: Rules = RULES) -> int:
    return int(at.timestamp()) // rules.qr_window_seconds


def qr_code(secret: bytes, zone_id: str, window: int) -> str:
    digest = hmac.new(secret, f"{zone_id}:{window}".encode(), hashlib.sha256).digest()
    return base64.b32encode(digest[:5]).decode()  # 8 characters


def qr_payload(secret: bytes, zone_id: str, at: datetime, rules: Rules = RULES) -> str:
    """What the zone screen displays at a given time."""
    return f"{QR_PREFIX}{zone_id}:{qr_code(secret, zone_id, qr_window(at, rules))}"


def parse_qr(payload: str) -> tuple[str, str] | None:
    if not payload.startswith(QR_PREFIX):
        return None
    zone_id, sep, code = payload[len(QR_PREFIX):].rpartition(":")
    if not sep or not zone_id or not code:
        return None
    return zone_id, code


def qr_is_valid(secret: bytes, zone_id: str, code: str, at: datetime, rules: Rules = RULES) -> bool:
    now = qr_window(at, rules)
    return any(
        hmac.compare_digest(qr_code(secret, zone_id, now - back), code.upper())
        for back in range(rules.qr_accepted_previous_windows + 1)
    )


def tag_signature(aes_key: bytes, tag_id: str, counter: int) -> str:
    """AES-CMAC over uid || counter (3 bytes, little endian), truncated to 8 bytes, hex."""
    mac = cmac.CMAC(algorithms.AES(aes_key))
    mac.update(bytes.fromhex(tag_id) + counter.to_bytes(3, "little"))
    return mac.finalize()[:8].hex().upper()


def tag_signature_is_valid(aes_key: bytes, tag_id: str, counter: int, signature: str) -> bool:
    if not 0 <= counter < 2**24:
        return False
    try:
        expected = tag_signature(aes_key, tag_id, counter)
    except ValueError:
        return False
    return hmac.compare_digest(expected, signature.upper())
