# Architecture du backend Riveo

## 1. Vue d'ensemble

```mermaid
flowchart LR
    FR[Fil rouge + Axel<br/>compteurs, réseau Astuce,<br/>temps réel] -->|PG_DSN = etl_metropole| PUB
    PV[Pipeline vélo de Pena<br/>Lovélo, événements,<br/>stationnements] -->|VELO_PG_DSN = etl_velo| VELO
    subgraph DB[Base PostgreSQL partagée : local ou Coolify]
        PUB[(public · transport<br/>realtime · simulation)]
        VELO[(velo)]
        RIV[(riveo)]
    end
    API[API Riveo<br/>FastAPI · riveo_api] -->|lit| PUB
    API -->|lit| VELO
    API -->|écrit| RIV
    S[app.sync] -->|stations Astuce + badges| RIV
    M[App mobile Riveo<br/>et console de test] -->|HTTP JSON| API
    C[Commerces partenaires] -->|encaissent les bons| API
```

Chaque pipeline **remplit** son schéma sans changer son code : seule son adresse de connexion change (D31). L'API
les **lit** sans jamais les modifier (privilèges par défaut en lecture seule) et gère son schéma `riveo` :
zones, stations de transport, badges, utilisateurs, passages, points, commerces, offres et bons. Aucun objet
Riveo ne dépend des tables des pipelines, qui peuvent être supprimées et rechargées.

## 2. Couches

| Couche | Dossier | Rôle | Dépend de |
|---|---|---|---|
| Routes | `app/api` | Valide les requêtes, authentifie, renvoie du JSON | services, data, domain |
| Services | `app/services` | Parcours d'un passage, points, bons : une transaction par requête, verrous | data, domain |
| Domaine | `app/domain` | Règles pures et testables : preuves, affluence, rives, paliers, réglages | rien |
| Données | `app/data` | SQL : connexion, carte, calcul d'affluence | domain |

Une requête ouvre **une connexion**, la valide si tout s'est bien passé, l'annule sinon. Aucune
tâche de fond, aucune boucle : la base dort quand personne n'utilise l'application. `/health` ne touche pas la
base ; `/health/db` la vérifie.

## 3. Base de données

```mermaid
erDiagram
    zones ||--o{ passages : "vers"
    users ||--o{ passages : "fait"
    nfc_tags ||--o{ passages : "preuve de transport"
    transit_stops ||--o{ nfc_tags : "porte"
    lovelo_stations ||--o{ nfc_tags : "porte"
    lovelo_stations ||--o{ lovelo_status : "relevés"
    events ||--o{ event_occurrences : "dates"
    users ||--o{ points_ledger : "solde"
    passages ||--o| points_ledger : "crédit"
    vouchers ||--o| points_ledger : "débit"
    merchants ||--o{ voucher_offers : "publie"
    voucher_offers ||--o{ vouchers : "émis"
    users ||--o{ vouchers : "possède"
```

| Groupe | Tables | Écrites par |
|---|---|---|
| `velo` (Pena) | `lovelo_stations`, `lovelo_status`, `bike_parkings`, `events`, `event_occurrences`, `event_lovelo`, `event_parkings`, `rejects`, `pipeline_runs`, vues `v_*` | pipeline vélo (ou le seed avec `--real-data`) |
| `public` (fil rouge) | `counters`, `counts_hourly` lues pour l'affluence ; `venues`, `events`… non lues | fil rouge |
| `transport` (Axel) | `feeds`, `stops`, `routes`, `service_profiles` lues par `app.sync` | pipeline d'Axel |
| `riveo` (migration 003) | `zones`, `transit_stops`, `nfc_tags`, `users`, `passages`, `points_ledger`, `merchants`, `voucher_offers`, `vouchers` | API |

Contraintes qui portent les règles, même en cas de requêtes simultanées :

- un passage crédité par personne, zone et jour (index unique partiel) ;
- un passage ouvert par personne et zone (index unique partiel) ;
- un crédit par passage, un débit par bon (`passage_id` et `voucher_id` uniques dans le journal) ;
- les émissions de bons et les crédits d'une personne sont sérialisés par un verrou sur sa ligne `users`.

## 4. Parcours d'un passage

```mermaid
sequenceDiagram
    participant U as Téléphone
    participant A as API
    participant B as Base
    U->>A: POST /passages {zone_id}
    A->>B: affluence de la zone maintenant
    A-->>U: passage ouvert, palier figé (x1, x2, x3)
    Note over U: à l'arrêt : lecture du badge NFC
    U->>A: POST /passages/{id}/transport {tag_id, counter, signature}
    A->>B: clé du badge, dernier compteur
    A-->>U: transport validé, bonus autre rive figé
    Note over U: dans la zone : scan du QR de l'écran
    U->>A: POST /passages/{id}/presence {qr, lat, lon}
    A->>B: contrôles (délai, QR, GPS, limites du jour)
    A->>B: passage crédité + ligne du journal
    A-->>U: points = base × multiplicateur
```

Refus possibles, chacun avec un code stable : `transport_required`, `tag_invalid`, `tag_replayed`,
`transport_too_old`, `qr_invalid`, `qr_wrong_zone`, `out_of_zone`, `already_credited_today`,
`daily_limit_reached`, `passage_expired`, `already_credited` (liste complète dans [API.md](API.md)).

## 5. Algorithmes

### 5.1 Preuve de transport : badge NFC signé

Le badge contient une clé AES secrète et un compteur qui augmente à chaque lecture. Le téléphone lit
`(tag_id, compteur, signature)` avec `signature = AES-CMAC(clé, uid ‖ compteur)` tronquée à 8 octets.
Le serveur, qui connaît la clé, recalcule la signature et exige un compteur **strictement supérieur** au
dernier accepté : une lecture copiée et rejouée est refusée. Modèle des puces NTAG 424 DNA, simplifié.

### 5.2 Preuve de présence : QR tournant + GPS

L'écran de la zone affiche `riveo:zone:<id>:<code>` avec
`code = base32(HMAC-SHA256(secret_zone, "<id>:<fenêtre de 30 s>"))[:8]`. Le serveur accepte la fenêtre
courante et la précédente (30 à 60 s de validité) et exige une position dans le rayon de la zone (+ 50 m).

### 5.3 Affluence et multiplicateur

```mermaid
flowchart TD
    L[Arrivées de vélos sur la dernière heure<br/>stations Lovélo de la zone] --> I
    R[Moyenne du même créneau<br/>les 4 semaines précédentes] --> I
    I["Indice = (arrivées + 2) / (référence + 2)"] --> T{"Au moins 5 arrivées<br/>de plus que d'habitude ?"}
    T -->|non| X1[x1]
    T -->|oui| P["Palier : < 1,2 → x1 · < 1,8 → x2 · sinon x3"]
    P --> F[Figé à l'ouverture du passage]
    X1 --> F
    F --> B["+1 si l'arrêt de départ est sur l'autre rive"]
    B --> Pts[Points = base × multiplicateur]
```

Une « arrivée » est une hausse du nombre de vélos entre deux relevés d'une station. Sans station, sans relevé
de moins d'une heure ou avec moins de 2 semaines d'historique, l'affluence est « inconnue » et vaut ×1.
La requête SQL (`app/data/affluence.py`) calcule toutes les zones en une fois (40 ms sur 164 000 relevés).

## 6. Sécurité

| Accès | Moyen |
|---|---|
| Utilisateur | Jeton secret aléatoire (`Authorization: Bearer`), seule son empreinte SHA-256 est stockée |
| Commerce | Clé `X-Merchant-Key`, empreinte stockée ; ne voit que les bons de ses offres |
| Administration | Clé `X-Admin-Key` (variable `RIVEO_ADMIN_KEY`) |
| Base | Rôle `riveo_api` : lecture seule sur le pipeline, lecture-écriture sur les tables Riveo |
