"""Personal routes: account, passages, points and vouchers."""
import uuid
from datetime import datetime

import psycopg
from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field

from app.api.deps import current_user
from app.api.schemas import (AUTH, MeOut, OfferOut, PassageOut, PointsOut, UserCreatedOut, VoucherOut,
                             errors)
from app.data.db import get_conn
from app.domain.clock import utc_now
from app.services import passages, wallet

router = APIRouter()


@router.post("/users", status_code=201, tags=["compte"], response_model=UserCreatedOut)
def create_user(conn: psycopg.Connection = Depends(get_conn), now: datetime = Depends(utc_now)) -> dict:
    """Crée une identité anonyme (D20). Le jeton n'est montré qu'une fois : le téléphone le garde."""
    user_id, token = wallet.create_user(conn, now)
    return {"user_id": str(user_id), "token": token}


@router.get("/me", tags=["compte"], response_model=MeOut, responses=errors(AUTH))
def me(user_id: uuid.UUID = Depends(current_user), conn: psycopg.Connection = Depends(get_conn)) -> dict:
    return {"user_id": str(user_id), "balance": wallet.balance(conn, user_id)}


@router.get("/me/points", tags=["points"], response_model=PointsOut, responses=errors(AUTH))
def my_points(user_id: uuid.UUID = Depends(current_user), conn: psycopg.Connection = Depends(get_conn)) -> dict:
    """Solde et historique (crédits de passages, débits de bons)."""
    return {"balance": wallet.balance(conn, user_id), "history": wallet.history(conn, user_id)}


class OpenPassage(BaseModel):
    zone_id: str


class TransportProof(BaseModel):
    tag_id: str = Field(min_length=2, max_length=32, pattern="^[0-9A-Fa-f]+$")
    counter: int = Field(ge=0)
    signature: str = Field(min_length=16, max_length=16, pattern="^[0-9A-Fa-f]+$")


class PresenceProof(BaseModel):
    qr: str = Field(max_length=200)
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


@router.get("/me/passages", tags=["passages"], response_model=list[PassageOut], responses=errors(AUTH))
def my_passages(user_id: uuid.UUID = Depends(current_user), conn: psycopg.Connection = Depends(get_conn),
                now: datetime = Depends(utc_now)) -> list[dict]:
    return passages.list_passages(conn, user_id, now)


@router.post("/passages", tags=["passages"], status_code=201, response_model=PassageOut,
             responses={200: {"model": PassageOut, "description": "Passage déjà ouvert pour cette zone, renvoyé tel quel."},
                        **errors(AUTH, (404, "zone_not_found"), (409, "already_credited_today"), (409, "daily_limit_reached"))})
def open_passage(body: OpenPassage, response: Response, user_id: uuid.UUID = Depends(current_user),
                 conn: psycopg.Connection = Depends(get_conn), now: datetime = Depends(utc_now)) -> dict:
    """Ouvre un passage vers une zone ; le palier d'affluence est figé maintenant (D14). Une zone déjà ouverte
    renvoie le même passage (200 au lieu de 201)."""
    passage, created = passages.open_passage(conn, user_id, body.zone_id, now)
    response.status_code = 201 if created else 200
    return passage


@router.post("/passages/{passage_id}/transport", tags=["passages"], response_model=PassageOut,
             responses=errors(AUTH, (404, "passage_not_found"), (409, "already_credited"), (409, "passage_expired"),
                              (409, "transport_already_validated"), (422, "tag_invalid"), (422, "tag_replayed")))
def transport(passage_id: uuid.UUID, body: TransportProof, user_id: uuid.UUID = Depends(current_user),
              conn: psycopg.Connection = Depends(get_conn), now: datetime = Depends(utc_now)) -> dict:
    """Preuve de transport : lecture d'un badge NFC signé (D5). Fige le bonus « autre rive »."""
    return passages.validate_transport(conn, user_id, passage_id, body.tag_id, body.counter, body.signature, now)


@router.post("/passages/{passage_id}/presence", tags=["passages"], response_model=PassageOut,
             responses=errors(AUTH, (404, "passage_not_found"), (409, "already_credited"), (409, "passage_expired"),
                              (409, "transport_required"), (409, "transport_too_old"), (409, "already_credited_today"),
                              (409, "daily_limit_reached"), (422, "qr_invalid"), (422, "qr_wrong_zone"), (422, "out_of_zone")))
def presence(passage_id: uuid.UUID, body: PresenceProof, user_id: uuid.UUID = Depends(current_user),
             conn: psycopg.Connection = Depends(get_conn), now: datetime = Depends(utc_now)) -> dict:
    """Preuve de présence : QR tournant de la zone + position GPS (D6). Crédite les points."""
    return passages.validate_presence(conn, user_id, passage_id, body.qr, body.lat, body.lon, now)


@router.get("/offers", tags=["bons"], response_model=list[OfferOut])
def offers(conn: psycopg.Connection = Depends(get_conn)) -> list[dict]:
    """Offres actives des commerces partenaires."""
    return wallet.list_offers(conn)


class VoucherRequest(BaseModel):
    offer_id: uuid.UUID


@router.post("/me/vouchers", status_code=201, tags=["bons"], response_model=VoucherOut,
             responses=errors(AUTH, (404, "offer_not_found"), (409, "insufficient_points")))
def issue_voucher(body: VoucherRequest, user_id: uuid.UUID = Depends(current_user),
                  conn: psycopg.Connection = Depends(get_conn), now: datetime = Depends(utc_now)) -> dict:
    """Échange des points contre un bon d'achat (D22)."""
    return wallet.issue_voucher(conn, user_id, body.offer_id, now)


@router.get("/me/vouchers", tags=["bons"], response_model=list[VoucherOut], responses=errors(AUTH))
def my_vouchers(user_id: uuid.UUID = Depends(current_user), conn: psycopg.Connection = Depends(get_conn),
                now: datetime = Depends(utc_now)) -> list[dict]:
    return wallet.list_vouchers(conn, user_id, now)
