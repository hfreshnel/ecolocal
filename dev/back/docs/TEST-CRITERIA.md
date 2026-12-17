# Critères de test du backend Riveo

Écrits avant de lancer les tests. Chaque critère est « réussi » ou « échoué ». Tous les tests
qui touchent la base tournent sur une **vraie base PostgreSQL** (Neon, projet `ecolocal-staging`,
branche `tests`). Résultats : `TEST-REPORT.md`.

## A. Socle

| # | Critère |
|---|---|
| A1 | `GET /health` répond 200 sans ouvrir de connexion à la base. |
| A2 | `GET /health/db` répond 200 et indique que la base répond. |
| A3 | Les migrations s'appliquent sur une base vide, puis une deuxième fois sans erreur ni changement. |
| A4 | Le rôle applicatif `riveo_api` ne peut pas écrire dans les tables du pipeline (`events`, `lovelo_status`…). |

## B. Données de la carte

| # | Critère |
|---|---|
| B1 | `GET /zones` renvoie toutes les zones avec rive, centre, rayon, points de base et affluence (indice, palier, libellé, état des données). |
| B2 | `GET /zones/{id}` renvoie les événements du jour et du lendemain de la zone et ses arrêts proches (bus, métro, Lovélo avec vélos et places disponibles). Zone inconnue : 404. |
| B3 | `GET /events` renvoie les occurrences d'une période, triées par date, avec la zone rattachée ; les événements annulés (statut 5) sont exclus. |
| B4 | `GET /stops` filtre par type et par distance autour d'un point. |

## C. Règles (fonctions pures)

| # | Critère |
|---|---|
| C1 | Le code QR d'une fenêtre est accepté ; celui de la fenêtre précédente aussi ; plus ancien, d'une autre zone ou modifié : refusé. |
| C2 | Une signature NFC correcte est acceptée ; une signature modifiée, une autre clé, ou un compteur non croissant : refusés. |
| C3 | Paliers : 1,19 → ×1 ; 1,2 → ×2 ; 1,79 → ×2 ; 1,8 → ×3. |
| C4 | Rive : un point du quai rive droite et un point de Saint-Sever donnent des rives différentes. |
| C5 | Distance haversine : écart < 1 % sur une distance connue. |

## D. Affluence sur la base

| # | Critère |
|---|---|
| D1 | Une zone dont les stations reçoivent beaucoup plus de vélos que d'habitude sur la dernière heure obtient le palier ×3. |
| D2 | Une zone au niveau habituel obtient ×1. |
| D3 | Sans relevé récent, sans station ou avec moins de 2 semaines d'historique : « inconnue », ×1. |

## E. Parcours de passage, de bout en bout

| # | Critère |
|---|---|
| E1 | `POST /users` crée un utilisateur et renvoie un jeton ; sans jeton ou avec un faux jeton, les routes personnelles répondent 401. |
| E2 | Parcours complet : ouvrir → tag NFC → QR + GPS → points crédités = base × multiplicateur ; le solde et l'historique le montrent. |
| E3 | Présence avant transport : refusée, aucun point. |
| E4 | Tag rejoué (même compteur) : refusé. |
| E5 | QR expiré, QR d'une autre zone ou GPS hors zone : refusé, aucun point. |
| E6 | Présence plus de 60 min après le transport : refusée. |
| E7 | Deuxième passage crédité dans la même zone le même jour : refusé. |
| E8 | Quatrième passage crédité le même jour (zones différentes) : refusé. |
| E9 | Transport depuis l'autre rive : bonus +1 appliqué et visible dans le passage. |
| E10 | Le palier d'affluence reste celui de l'ouverture, même si l'affluence change ensuite. |
| E11 | Ouvrir deux fois la même zone renvoie le même passage. |
| E12 | Une preuve envoyée deux fois après crédit ne crédite pas une seconde fois. |

## F. Bons d'achat

| # | Critère |
|---|---|
| F1 | `GET /offers` liste les offres actives avec commerce, valeur et coût. |
| F2 | Échanger des points contre un bon : bon émis avec code unique, solde diminué du coût. |
| F3 | Points insuffisants : refusé, solde inchangé. |
| F4 | Deux échanges simultanés ne peuvent pas rendre le solde négatif. |
| F5 | Le commerce de l'offre encaisse le bon une fois ; deuxième encaissement, autre commerce ou fausse clé : refusés. |

## G. Données générées et sécurité

| # | Critère |
|---|---|
| G1 | `python -m app.seed` remplit la base staging : au moins 10 zones, 40 stations, 100 000 relevés, 300 événements, 100 arrêts, 500 utilisateurs, 3 000 passages, 20 commerces. |
| G2 | Après génération, au moins une zone a un palier ×2 ou ×3 et au moins une un palier ×1. |
| G3 | Les routes d'administration refusent l'accès sans la bonne clé (401). |
| G4 | Aucun secret dans le dépôt (`git grep` des mots de passe Neon : aucun résultat). |
| G5 | L'API lancée avec uvicorn sur la base staging répond sur un parcours complet (essai manuel par requêtes HTTP). |

## H. Staging en ligne (https://riveo-staging.kete.digital)

Écrits avant le premier déploiement, le 17 décembre.

| # | Critère |
|---|---|
| H1 | `/health` répond 200 en HTTPS avec un certificat valide. |
| H2 | `/health/db` répond 200 et compte les 13 zones de la base staging. |
| H3 | La version servie est la bonne : `/openapi.json` annonce la version 0.3.0 et 20 chemins ; `/docs` s'affiche. |
| H4 | Parcours complet en HTTPS : utilisateur, passage, badge, QR + GPS, points crédités, bon émis puis encaissé une seule fois. |
| H5 | Les routes d'administration refusent l'accès sans clé (401). |
