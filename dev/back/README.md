# Riveo API (backend)

API FastAPI du POC Riveo. Elle sert la carte (zones, événements, arrêts), vérifie les preuves d'un passage
(badge NFC signé, QR tournant + GPS), calcule le multiplicateur d'affluence, tient le journal des points et
émet les bons d'achat des commerces partenaires.

| Document | Contenu |
|---|---|
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Couches, base de données, parcours d'un passage, algorithmes |
| [docs/DECISIONS.md](docs/DECISIONS.md) | Hypothèses et règles retenues (D1 à D28), avec leurs limites |
| [docs/API.md](docs/API.md) | Contrat des routes, erreurs, correspondance avec le mobile |
| [docs/TEST-CRITERIA.md](docs/TEST-CRITERIA.md) | Critères de test, écrits avant les tests |
| [docs/TEST-REPORT.md](docs/TEST-REPORT.md) | Résultat critère par critère |

## Installer

Depuis la racine du dépôt, Python 3.11 ou plus :

```bash
python -m venv .venv
.venv/Scripts/pip install -r dev/back/requirements-dev.txt     # Windows
# .venv/bin/pip install -r dev/back/requirements-dev.txt       # macOS / Linux
```

## Configurer

Les secrets ne sont jamais dans le dépôt. Créer un fichier hors du dépôt avec les variables de
[`.env.example`](.env.example), puis donner son chemin dans `RIVEO_ENV_FILE`.

Bases Neon (organisation Kete) :

| Projet | Branche | Rôle |
|---|---|---|
| `ecolocal` | `main` | Production : schéma appliqué, aucune donnée générée |
| `ecolocal-staging` | `main` | Essais et démonstration : données générées |
| `ecolocal-staging` | `tests` | Vidée et remplie par la suite de tests |

Le rôle de l'API, `riveo_api`, se crée **en SQL** sur chaque branche (jamais par l'API Neon : les rôles créés
par l'API héritent de `neon_superuser` et pourraient écrire dans les tables du pipeline) :

```sql
CREATE ROLE riveo_api WITH LOGIN PASSWORD '...';
GRANT CONNECT ON DATABASE neondb TO riveo_api;
```

Ses droits sur les tables sont donnés par la migration `004`.

## Lancer

Depuis `dev/back` :

```bash
export RIVEO_ENV_FILE=/chemin/vers/ecolocal-staging.env
python -m app.migrate                 # applique migrations/*.sql (une fois chacune)
python -m app.seed --reset            # génère les données de test (staging uniquement)
python -m app.seed --reset --real-data C:/Users/<toi>/Downloads   # vraies stations, événements, parkings (D29)
python -m app.import_gtfs <GTFS.zip>  # vrais arrêts Astuce, dès réception des fichiers d'Axel (D30)
python -m uvicorn app.main:app --port 8000
```

Documentation interactive : http://localhost:8000/docs
Console de test : http://localhost:8000/console/ (dossier `console/`, HTML, CSS et JS sans build). Elle reprend
les écrans du mobile (Explorer, fiche de zone, Mon passage, Mes passages, Mes points) branchés sur l'API, et ajoute
des coulisses : compte, position GPS simulée, lecture de badge, écran QR de la zone, caisse d'un commerce, journal
de chaque appel. Le badge et l'écran demandent la clé d'administration (`RIVEO_ADMIN_KEY`, à coller dans la console).

Le générateur produit 4 semaines de relevés Lovélo et 12 h « à venir » qui servent de flux en direct simulé :
l'affluence reste calculable pendant 12 h, puis il faut relancer `python -m app.seed --reset`.
`--keys-out FICHIER` écrit la clé du commerce de démonstration hors du dépôt.

## Tester

```bash
export RIVEO_ENV_FILE=/chemin/vers/ecolocal-staging.env   # doit contenir TEST_OWNER_URI et TEST_DATABASE_URL
python -m pytest -q
```

Les tests tournent sur une vraie base PostgreSQL (branche `tests`), avec une horloge figée.

## Déployer (staging)

| Élément | Valeur |
|---|---|
| Adresse | https://riveo-staging.kete.digital (documentation : `/docs`), **pas encore en ligne** : le premier build a échoué le 17 décembre, faute de réseau sur le serveur (environ 3 Ko/s vers PyPI) |
| Hébergement | Coolify, application `riveo-api-staging`, construite depuis ce `Dockerfile` (dossier `dev/back`) |
| Branche suivie | `JC-backend` |
| Variables | `DATABASE_URL` (rôle `riveo_api`, projet Neon `ecolocal-staging`), `RIVEO_ADMIN_KEY` |

Les migrations ne tournent pas au démarrage du conteneur : elles s'appliquent depuis un poste avec
`python -m app.migrate` (rôle propriétaire), avant le déploiement qui en a besoin.

## Organisation du code

```text
app/
  main.py            application FastAPI, gestion des erreurs
  config.py          variables d'environnement
  migrate.py         migrations SQL
  seed.py            générateur de données (aléatoires, ou réelles avec --real-data)
  real_data.py       lecture des fichiers réels du pipeline (Lovélo, OpenAgenda, parkings)
  import_gtfs.py     import des arrêts Astuce officiels
  api/               routes HTTP (carte, compte et passages, commerces et administration)
  services/          parcours d'un passage, points et bons (transactions)
  domain/            règles pures : preuves, affluence, rives, paliers, réglages
  data/              requêtes SQL : connexion, carte, affluence
migrations/          001-002 schéma du pipeline vélo (copié de la branche penaclaire), 003 Riveo, 004 droits
tests/               critères A à G
```
