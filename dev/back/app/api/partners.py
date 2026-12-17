"""Merchant and administration routes."""
import uuid
from datetime import datetime

import psycopg
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.deps import current_merchant, require_admin
from app.api.schemas import (AUTH, DisplayCodeOut, MerchantCreatedOut, OfferCreatedOut, SourceOut, SyncOut, TagReadingOut,
                             VoucherOut, errors)
from app.data import catalog, status
from app.data.db import get_conn
from app.domain import proofs
from app.domain.clock import utc_now
from app.domain.errors import ApiError
from app.domain.rules import RULES
from app.services import wallet
from app.sync import sync

merchant_router = APIRouter(prefix="/merchant", tags=["commerces"])
admin_router = APIRouter(prefix="/admin", tags=["administration"], dependencies=[Depends(require_admin)])


@merchant_router.post("/vouchers/{code}/redeem", response_model=VoucherOut,
                      responses=errors(AUTH, (404, "voucher_not_found"), (409, "voucher_already_redeemed"), (409, "voucher_expired")))
def redeem(code: str, merchant: dict = Depends(current_merchant), conn: psycopg.Connection = Depends(get_conn),
           now: datetime = Depends(utc_now)) -> dict:
    """Encaisse un bon présenté en caisse : une seule fois, seulement chez le commerce de l'offre."""
    return wallet.redeem_voucher(conn, merchant["merchant_id"], code, now)


@admin_router.get("/zones/{zone_id}/display-code", response_model=DisplayCodeOut, responses=errors(AUTH, (404, "zone_not_found")))
def display_code(zone_id: str, conn: psycopg.Connection = Depends(get_conn), now: datetime = Depends(utc_now)) -> dict:
    """Ce qu'affiche l'écran de la zone en ce moment (simulation de l'écran, D7)."""
    zone = catalog.get_zone(conn, zone_id, with_secret=True)
    if zone is None:
        raise ApiError(404, "zone_not_found", "Zone introuvable.")
    window = proofs.qr_window(now)
    return {"zone_id": zone_id, "qr": proofs.qr_payload(bytes(zone["qr_secret"]), zone_id, now),
            "valid_until": datetime.fromtimestamp((window + 1) * RULES.qr_window_seconds, now.tzinfo)}


@admin_router.post("/tags/{tag_id}/tap", response_model=TagReadingOut, responses=errors(AUTH, (404, "tag_not_found")))
def simulate_tap(tag_id: str, conn: psycopg.Connection = Depends(get_conn)) -> dict:
    """Simule la lecture d'un badge physique (D7) : renvoie ce que le téléphone lirait sur le tag."""
    tag = conn.execute("SELECT * FROM nfc_tags WHERE tag_id = %s", (tag_id.upper(),)).fetchone()
    if tag is None:
        raise ApiError(404, "tag_not_found", "Badge introuvable.")
    counter = tag["last_counter"] + 1
    return {"tag_id": tag["tag_id"], "counter": counter, "stop_kind": tag["stop_kind"], "stop_id": tag["stop_id"],
            "signature": proofs.tag_signature(bytes(tag["aes_key"]), tag["tag_id"], counter)}


class MerchantIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    category: str = Field(min_length=1, max_length=60)
    address: str | None = None
    lat: float | None = None
    lon: float | None = None


@admin_router.post("/merchants", status_code=201, response_model=MerchantCreatedOut, responses=errors(AUTH))
def create_merchant(body: MerchantIn, conn: psycopg.Connection = Depends(get_conn)) -> dict:
    """Ajoute un commerce partenaire ; sa clé d'encaissement n'est montrée qu'une fois."""
    merchant_id, key = wallet.create_merchant(conn, body.name, body.category, body.address, body.lat, body.lon)
    return {"merchant_id": str(merchant_id), "api_key": key}


class OfferIn(BaseModel):
    merchant_id: uuid.UUID
    title: str = Field(min_length=1, max_length=160)
    value_cents: int = Field(gt=0)
    points_cost: int = Field(gt=0)


@admin_router.post("/offers", status_code=201, response_model=OfferCreatedOut, responses=errors(AUTH, (404, "merchant_not_found")))
def create_offer(body: OfferIn, conn: psycopg.Connection = Depends(get_conn)) -> dict:
    return {"offer_id": str(wallet.create_offer(conn, body.merchant_id, body.title, body.value_cents, body.points_cost))}


@admin_router.get("/sources", response_model=list[SourceOut], response_model_by_alias=True, responses=errors(AUTH))
def list_sources(conn: psycopg.Connection = Depends(get_conn)) -> list[dict]:
    """Ce que chaque pipeline a chargé dans la base partagée (D31) : tables présentes, volumes, dernière donnée."""
    return status.sources(conn)


@admin_router.post("/sync", response_model=SyncOut, responses=errors(AUTH))
def run_sync(conn: psycopg.Connection = Depends(get_conn)) -> dict:
    """Après un chargement des pipelines : copie les stations Astuce et pose un badge sur chaque nouvelle station."""
    return sync(conn)
