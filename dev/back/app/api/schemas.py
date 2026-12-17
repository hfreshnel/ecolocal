"""Response schemas: they document every route in /docs and filter what leaves the API."""
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class ErrorOut(BaseModel):
    error: str = Field(description="Code stable, en anglais, à tester côté client.", examples=["transport_required"])
    message: str = Field(description="Message en français, à afficher tel quel.",
                         examples=["Validez d'abord votre transport avec le badge."])


def errors(*codes: tuple[int, str]) -> dict:
    """OpenAPI description of the refusals a route can return."""
    grouped: dict[int, list[str]] = {}
    for status, code in codes:
        grouped.setdefault(status, []).append(code)
    return {status: {"model": ErrorOut, "description": "Refus : " + ", ".join(f"`{c}`" for c in names)}
            for status, names in grouped.items()}


AUTH = (401, "unauthorized")


class HealthOut(BaseModel):
    status: str = Field(examples=["ok"])
    service: str = Field(examples=["riveo-api"])


class HealthDbOut(BaseModel):
    status: str = Field(examples=["ok"])
    database_time: datetime
    zones: int = Field(description="Nombre de zones en base.")


class AffluenceOut(BaseModel):
    index: float | None = Field(description="Arrivées de vélos de la dernière heure comparées au même créneau des "
                                            "4 semaines précédentes (lissé). Absent si l'affluence est inconnue.")
    tier: int = Field(ge=1, le=3, description="Palier : 1, 2 ou 3 (multiplicateur avant bonus de rive).")
    label: str = Field(description="« habituelle », « soutenue », « forte » ou « inconnue ».")
    data_status: Literal["ok", "no_station", "stale", "no_history"] = Field(
        description="`no_station` : aucune station Lovélo dans la zone ; `stale` : aucun relevé depuis 1 h ; "
                    "`no_history` : moins de 2 semaines d'historique.")
    live_arrivals: float | None = Field(description="Arrivées de vélos sur la dernière heure.")
    reference_arrivals: float | None = Field(description="Moyenne des arrivées sur le même créneau, semaines passées.")


class ZoneOut(BaseModel):
    zone_id: str = Field(examples=["saint-marc"])
    name: str = Field(examples=["Saint-Marc"])
    description: str | None
    bank: Literal["left", "right"] = Field(description="Rive de la Seine : `right` au nord, `left` au sud.")
    lat: float
    lon: float
    radius_m: int = Field(description="Rayon de la zone en mètres (contrôle GPS).")
    base_points: int = Field(description="Points d'un passage avant multiplicateur.")
    affluence: AffluenceOut
    multiplier_preview: int = Field(description="Multiplicateur si l'on ouvre un passage maintenant, hors bonus de rive.")
    points_preview: int = Field(description="`base_points × multiplier_preview`.")
    events_today: int = Field(description="Occurrences d'événements restant aujourd'hui dans la zone.")


class EventOut(BaseModel):
    event_uid: int
    title: str
    keywords: list[str]
    venue_name: str | None
    address: str | None
    city: str | None
    lat: float | None
    lon: float | None
    status: int | None = Field(description="1 programmé, 2 reporté, 3 en ligne, 4 complet, 6 déplacé (5 annulé : jamais renvoyé).")
    url: str | None
    begins_at: datetime
    ends_at: datetime
    zone_id: str | None = Field(description="Zone la plus proche dont le rayon contient l'événement, sinon absent.")


class StopOut(BaseModel):
    stop_id: str
    kind: Literal["bus", "metro", "lovelo"]
    name: str
    lat: float
    lon: float
    lines: list[str] = Field(description="Lignes desservies (bus, métro).")
    capacity: int | None = Field(description="Lovélo : nombre de bornes.")
    bikes_available: int | None = Field(description="Lovélo : vélos au dernier relevé.")
    docks_available: int | None = Field(description="Lovélo : places libres au dernier relevé.")
    reported_at: datetime | None = Field(description="Lovélo : heure du dernier relevé (jamais dans le futur).")
    has_tag: bool = Field(description="Un badge NFC Riveo est posé à cet arrêt.")
    tag_id: str | None = Field(description="Identifiant imprimé du badge NFC posé à cet arrêt (public ; la clé reste secrète).")
    bank: Literal["left", "right"] = Field(description="Rive de l'arrêt : partir de l'autre rive que la zone donne +1.")
    distance_m: float | None = Field(description="Distance au point demandé, si une position est donnée.")


class ZoneDetailOut(ZoneOut):
    events: list[EventOut] = Field(description="Événements d'aujourd'hui et de demain dans la zone.")
    stops: list[StopOut] = Field(description="Arrêts à moins de (rayon + 300 m) du centre, du plus proche au plus loin.")


class UserCreatedOut(BaseModel):
    user_id: uuid.UUID
    token: str = Field(description="Jeton secret, montré une seule fois. À envoyer en `Authorization: Bearer`.")


class MeOut(BaseModel):
    user_id: uuid.UUID
    balance: int = Field(description="Solde de points.")


class LedgerEntryOut(BaseModel):
    entry_id: int
    amount: int = Field(description="Positif pour un passage crédité, négatif pour un bon.")
    reason: Literal["passage", "voucher"]
    created_at: datetime
    passage_id: uuid.UUID | None
    voucher_id: uuid.UUID | None
    label: str | None = Field(description="Nom de la zone ou titre de l'offre.")
    multiplier: int | None


class PointsOut(BaseModel):
    balance: int
    history: list[LedgerEntryOut]


class PassageAffluenceOut(BaseModel):
    index: float | None
    tier: int = Field(description="Palier figé à l'ouverture du passage.")


class PassageTransportOut(BaseModel):
    at: datetime
    stop_kind: Literal["transit", "lovelo"]
    stop_id: str
    crossing_bonus: bool = Field(description="L'arrêt est sur l'autre rive que la zone : +1 au multiplicateur.")


class PassageOut(BaseModel):
    passage_id: uuid.UUID
    zone_id: str
    zone_name: str
    status: Literal["open", "transport_ok", "credited", "expired"]
    local_day: str = Field(description="Jour (heure de Paris) du passage.")
    opened_at: datetime
    expires_at: datetime = Field(description="Au-delà, le passage expire sans points.")
    base_points: int
    affluence: PassageAffluenceOut
    transport: PassageTransportOut | None
    multiplier: int = Field(description="Palier + bonus de rive (connu après le transport).")
    points: int = Field(description="Points crédités, ou attendus si le passage n'est pas encore crédité.")
    presence_at: datetime | None
    credited_at: datetime | None


class OfferOut(BaseModel):
    offer_id: uuid.UUID
    title: str
    value_cents: int = Field(description="Valeur du bon en centimes d'euro.")
    points_cost: int
    active: bool
    merchant_id: uuid.UUID
    merchant_name: str
    category: str
    address: str | None
    lat: float | None
    lon: float | None


class VoucherOut(BaseModel):
    voucher_id: uuid.UUID
    code: str = Field(description="Code à présenter en caisse (10 caractères).")
    status: Literal["issued", "redeemed", "expired"]
    issued_at: datetime
    expires_at: datetime
    redeemed_at: datetime | None
    offer_id: uuid.UUID
    title: str
    value_cents: int
    points_cost: int
    merchant_id: uuid.UUID
    merchant_name: str


class SourceOut(BaseModel):
    source: Literal["velo", "compteurs", "transport", "riveo"]
    label: str
    schema_name: str = Field(alias="schema", description="Schéma PostgreSQL où la source écrit.")
    loaded: bool = Field(description="Faux tant que le pipeline n'a pas créé ses tables.")
    figures: dict[str, int | str | datetime | None] = Field(description="Chiffres clés ; *_estime(e)s = estimation PostgreSQL.")

    model_config = {"populate_by_name": True}


class SyncOut(BaseModel):
    transit_stations: int | None = Field(None, description="Stations Astuce copiées depuis le schéma transport.")
    transit_metro: int | None = None
    transit_tags_created: int = 0
    lovelo_tags_created: int | None = None


class DisplayCodeOut(BaseModel):
    zone_id: str
    qr: str = Field(description="Contenu du QR affiché par l'écran de la zone.", examples=["riveo:zone:saint-marc:K3J7Q2WA"])
    valid_until: datetime = Field(description="Fin de la fenêtre courante (le code reste accepté 30 s de plus).")


class TagReadingOut(BaseModel):
    tag_id: str
    counter: int
    stop_kind: Literal["transit", "lovelo"]
    stop_id: str
    signature: str


class MerchantCreatedOut(BaseModel):
    merchant_id: uuid.UUID
    api_key: str = Field(description="Clé d'encaissement, montrée une seule fois (en-tête `X-Merchant-Key`).")


class OfferCreatedOut(BaseModel):
    offer_id: uuid.UUID


class DatabaseIn(BaseModel):
    url: str = Field(description="Adresse PostgreSQL du rôle riveo_api (DATABASE_URL écrite par le script d'installation).",
                     examples=["postgresql://riveo_api:motdepasse@hote:5432/riveo"])


class DatabaseOut(BaseModel):
    origin: Literal["page", "environment", "none"] = Field(
        description="page : adresse enregistrée depuis /setup/ ; environment : variable DATABASE_URL ; none : aucune.")
    host: str | None = None
    port: int | None = None
    database: str | None = None
    user: str | None = None
    reachable: bool = Field(False, description="La base répond avec cette adresse.")
    riveo_ready: bool = Field(False, description="Le schéma riveo existe et ce rôle peut le lire et l'écrire.")
    zones: int | None = None
    server_version: str | None = None
    error: str | None = Field(None, description="Pourquoi la base ne répond pas (sans le mot de passe).")
