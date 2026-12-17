# Contrat de l'API Riveo

Documentation interactive et schémas exacts : `/docs` (OpenAPI) quand l'API tourne. Dates en ISO 8601 UTC.
Toute erreur métier a la forme `{"error": "<code stable>", "message": "<texte en français à afficher>"}`.

## 1. Routes

| Méthode | Route | Accès | Rôle |
|---|---|---|---|
| GET | `/health` | public | L'API répond (ne touche pas la base) |
| GET | `/health/db` | public | La base répond |
| GET | `/zones` | public | Zones avec affluence, multiplicateur et points en aperçu, événements du jour |
| GET | `/zones/{zone_id}` | public | Fiche : + événements d'aujourd'hui et demain, arrêts proches avec vélos et places |
| GET | `/events?from=&to=&zone_id=&limit=` | public | Occurrences d'une période (par défaut : maintenant + 48 h), annulées exclues |
| GET | `/stops?kind=&lat=&lon=&radius_m=&limit=` | public | Arrêts bus, métro, stations Lovélo ; tri par distance si position donnée ; `tag_id` (badge posé) et `bank` (rive) |
| POST | `/users` | public | Crée une identité anonyme ; renvoie `token` une seule fois |
| GET | `/me` | jeton | Identifiant et solde |
| GET | `/me/points` | jeton | Solde et historique (crédits et débits) |
| GET | `/me/passages` | jeton | Passages, du plus récent au plus ancien |
| POST | `/passages` | jeton | `{zone_id}` → ouvre un passage (201), ou renvoie celui déjà ouvert (200) |
| POST | `/passages/{id}/transport` | jeton | `{tag_id, counter, signature}` lus sur le badge NFC |
| POST | `/passages/{id}/presence` | jeton | `{qr, lat, lon}` : QR scanné sur l'écran de la zone + position |
| GET | `/offers` | public | Offres des commerces partenaires |
| POST | `/me/vouchers` | jeton | `{offer_id}` → échange des points contre un bon (201) |
| GET | `/me/vouchers` | jeton | Bons de la personne (`issued`, `redeemed`, `expired`) |
| POST | `/merchant/vouchers/{code}/redeem` | `X-Merchant-Key` | Le commerce encaisse un bon |
| GET | `/admin/zones/{zone_id}/display-code` | `X-Admin-Key` | Ce qu'affiche l'écran de la zone (simulation) |
| POST | `/admin/tags/{tag_id}/tap` | `X-Admin-Key` | Ce que le téléphone lirait sur le badge (simulation) |
| POST | `/admin/merchants`, `/admin/offers` | `X-Admin-Key` | Ajout de commerces et d'offres |
| GET | `/admin/sources` | `X-Admin-Key` | Ce que chaque pipeline a chargé : schéma, volumes, dernière donnée (D31) |
| POST | `/admin/sync` | `X-Admin-Key` | Copie les stations Astuce du schéma `transport` et pose un badge sur chaque nouvelle station |
| GET | `/admin/database` | `X-Admin-Key` | Base utilisée (hôte, base, rôle, sans mot de passe), origine (page ou variable) et état (D32) |
| PUT | `/admin/database` | `X-Admin-Key` | `{url}` : teste puis branche l'API sur cette base, sans redémarrage ; 422 si injoignable ou non installée |
| DELETE | `/admin/database` | `X-Admin-Key` | Oublie l'adresse de la page : retour à la variable `DATABASE_URL` |

Jeton : en-tête `Authorization: Bearer <token>`.

## 2. Exemple : `GET /zones/{zone_id}` (extrait réel, données générées)

```json
{
  "zone_id": "saint-marc", "name": "Saint-Marc", "description": "Le marché Saint-Marc.",
  "bank": "right", "lat": 49.439, "lon": 1.1045, "radius_m": 400, "base_points": 100,
  "affluence": {"index": 9.412, "tier": 3, "label": "forte", "data_status": "ok",
                "live_arrivals": 38.0, "reference_arrivals": 2.25},
  "multiplier_preview": 3, "points_preview": 300, "events_today": 1,
  "events": [{"event_uid": 95734906, "title": "Atelier compost · Saint-Marc", "keywords": ["atelier", "réparation"],
              "venue_name": "Saint-Marc", "lat": 49.4385, "lon": 1.1065, "status": 1,
              "begins_at": "2026-12-16T22:15:00Z", "ends_at": "2026-12-17T01:15:00Z", "zone_id": "saint-marc"}],
  "stops": [{"stop_id": "lov-019", "kind": "lovelo", "name": "Saint-Marc A", "capacity": 30,
             "bikes_available": 16, "docks_available": 14, "reported_at": "2026-12-16T22:30:00Z",
             "has_tag": true, "distance_m": 133.2, "lines": []},
            {"stop_id": "bus-026", "kind": "bus", "name": "Saint-Marc · Grand Pont", "lines": ["5", "F1"],
             "has_tag": true, "distance_m": 432.3}]
}
```

`affluence.data_status` : `ok`, `no_station`, `stale` (aucun relevé depuis 1 h), `no_history` (moins de 2 semaines).
Hors `ok`, le libellé vaut « inconnue » et le palier 1.

## 3. Passage (réponse des routes `/passages…`)

```json
{
  "passage_id": "…", "zone_id": "jardin-des-plantes", "zone_name": "Jardin des Plantes",
  "status": "credited", "local_day": "2026-12-16",
  "opened_at": "…", "expires_at": "…", "base_points": 130,
  "affluence": {"index": 4.1, "tier": 3},
  "transport": {"at": "…", "stop_kind": "transit", "stop_id": "bus-031", "crossing_bonus": true},
  "multiplier": 4, "points": 520, "presence_at": "…", "credited_at": "…"
}
```

`status` : `open` → `transport_ok` → `credited`, ou `expired` après 3 h. Avant le crédit, `points` donne le gain
attendu avec le multiplicateur connu à ce stade.

## 4. Codes d'erreur

| HTTP | Code | Quand |
|---|---|---|
| 401 | `unauthorized` | Jeton, clé commerce ou clé d'administration absent ou faux |
| 404 | `zone_not_found`, `passage_not_found`, `offer_not_found`, `voucher_not_found`, `tag_not_found`, `merchant_not_found` | Ressource inconnue (ou passage d'une autre personne) |
| 409 | `already_credited_today` | Déjà des points dans cette zone aujourd'hui |
| 409 | `daily_limit_reached` | 3 passages crédités aujourd'hui |
| 409 | `passage_expired` | Passage ouvert depuis plus de 3 h |
| 409 | `already_credited` | Preuve envoyée sur un passage déjà crédité |
| 409 | `transport_already_validated` | Deuxième preuve de transport |
| 409 | `transport_required` | Présence envoyée avant le transport |
| 409 | `transport_too_old` | Présence plus de 60 min après le transport |
| 422 | `tag_invalid` | Signature fausse, badge inconnu ou désactivé |
| 422 | `tag_replayed` | Compteur déjà utilisé (lecture copiée) |
| 422 | `qr_invalid` | QR expiré, modifié ou pas un code Riveo |
| 422 | `qr_wrong_zone` | QR d'une autre zone |
| 422 | `out_of_zone` | Position hors de la zone |
| 409 | `insufficient_points` | Solde trop faible pour le bon |
| 409 | `voucher_already_redeemed`, `voucher_expired` | Encaissement impossible |
| 409 | `conflict` | Deux requêtes identiques simultanées : la seconde est refusée |
| 422 | `invalid_period`, `invalid_position` | Paramètres incohérents |

## 5. Correspondance avec le mobile (`dev/mobile/.../domain/Models.kt`)

| Mobile (mock) | API |
|---|---|
| `RiveoEvent.zone`, `latitude`, `longitude` | L'événement porte `zone_id` ; la zone donne nom, centre et rayon |
| `RiveoEvent.basePoints` | `zone.base_points` (la récompense porte sur la zone, D1) |
| `RiveoEvent.multiplier` | `zone.multiplier_preview` (aperçu) puis `passage.multiplier` (définitif) |
| `RiveoEvent.attendance` (« Forte », « Soutenue », « Habituelle ») | `zone.affluence.label` (même vocabulaire, plus « inconnue ») |
| `TransportStop.detail` | À composer depuis `lines` (bus, métro) ou `bikes_available` / `docks_available` (Lovélo) |
| `TransportKind.BIKE` | `kind = "lovelo"` |
| `RiveoRepository.begin(eventId)` | `POST /passages {zone_id}` |
| `validateNfc` puis `validateQr` | `POST …/transport` **puis** `POST …/presence` : l'ordre est imposé (D4) |
| `Passage.creditedAt`, `earnedPoints` | `passage.credited_at`, `passage.points` |
| Solde dérivé du journal local | `GET /me/points` |
| `reset()` (démo) | Pas d'équivalent : un nouveau `POST /users` donne un compte vierge |

Ce que le mobile doit changer : lire le contenu du tag NFC (et non sa seule présence) et le contenu du QR,
envoyer la position GPS avec le QR, garder le jeton reçu de `POST /users`, et suivre l'ordre transport puis présence.
