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

## Configurer : une base partagée par les deux pipelines et l'API

Une seule base PostgreSQL 17, découpée en schémas (D31). Chaque pipeline écrit dans son schéma, sans changer
son code : seule son adresse de connexion change. L'API écrit dans `riveo` et lit tout le reste.

| Schéma | Écrit par | Rôle | Variable à donner |
|---|---|---|---|
| `public`, `transport`, `realtime`, `simulation`, `analytics` | fil rouge et Axel | `etl_metropole` | `METROPOLE_URI` → leur `PG_DSN` |
| `velo` | pipeline vélo de Pena | `etl_velo` (ses tables sans préfixe arrivent dans `velo`) | `VELO_URI` → son `VELO_PG_DSN` |
| `riveo` | migrations, seed, sync | `riveo_owner` | `OWNER_URI` |
| `riveo` (lecture de tout le reste) | l'API | `riveo_api` | `DATABASE_URL` |

Aucune clé étrangère ni vue de Riveo ne dépend des tables des pipelines : le fil rouge peut les supprimer et
les recharger (`DROP TABLE … CASCADE`) sans toucher aux données Riveo. Les droits de lecture suivent
automatiquement les nouvelles tables (privilèges par défaut).

### Installer la base (locale, Coolify ou Neon)

```bash
# Base locale : soit Docker,
RIVEO_PG_PASSWORD=<mot de passe> docker compose up -d            # PostgreSQL 17 sur le port 5434
# soit les binaires PostgreSQL 17 (initdb + pg_ctl -o "-p 5434").

python -m app.setup_db --admin-url postgresql://postgres:<mdp>@localhost:5434/postgres \
       --pipeline-schemas --env-out ../../../.secrets/riveo-local.env
```

`setup_db` crée la base `riveo`, les quatre rôles avec des mots de passe générés, les schémas et les droits,
applique les migrations Riveo, et écrit les quatre adresses plus une `RIVEO_ADMIN_KEY` dans le fichier
indiqué, **hors du dépôt** (il refuse un chemin dans le dépôt). `--pipeline-schemas` crée aussi les tables vides
des pipelines à partir de `pipelines/` (copies du schéma de Pena et du schéma d'Axel) : utile pour tester avant
leur premier chargement. Le relancer change les mots de passe. `--grant-only` redonne seulement les droits de
lecture si un pipeline a créé des tables avec un autre rôle.

Taille : jusqu'à 15 Go de données des pipelines. Prévoir au moins 40 Go de disque là où tourne la base.

### Installer une base complète en une commande (D32)

```bash
python -m app.bootstrap --admin-url postgresql://postgres:<mdp>@<hote>:5432/postgres \
       --env-out /chemin/hors/depot/riveo.env [--oa-key <clé OpenAgenda>] [--with-simulation]
```

| Étape | Ce qu'elle fait | Code lancé |
|---|---|---|
| `setup` | base, quatre rôles, schémas, tables vides des pipelines, migrations Riveo | `app.setup_db` |
| `velo` | stations et relevé Lovélo, stationnements vélo, événements OpenAgenda (avec `--oa-key`) | `etl.run_velo` (branche `penaclaire`) |
| `counters` | comptages vélo horaires du portail de la Métropole (fil rouge) | `chargement/load_comptages.py` (branche d'Axel) |
| `gtfs` | GTFS Astuce : téléchargement, nettoyage, chargement dans `transport` | collecteur, `clean_gtfs`, `load_gtfs` |
| `realtime` | un cycle temps réel Astuce | `etl.run_astuce_realtime` |
| `simulation` | fréquentation simulée (plusieurs Go, non lue par l'API), seulement avec `--with-simulation` | `simulation.frequentation` |
| `riveo` | zones, un badge par station, utilisateurs, commerces, offres et bons de démonstration | `app.seed` (+ `app.sync`) |

Les pipelines tournent depuis leurs branches, sans modification, extraites dans `.pipelines/` (worktrees git,
ignorés) avec un virtualenv commun ; chacun ne reçoit que son adresse. `--steps a,b` ou `--skip a,b` choisit les
étapes ; `--real-data DIR` remplace la collecte vélo par les fichiers déjà reçus ; `--keep-going` continue après
un échec. À la fin, le script affiche l'état de chaque source : collez la ligne `DATABASE_URL` du fichier dans
la page **`/setup/`** de l'API (clé `RIVEO_ADMIN_KEY`). L'API la teste, la garde et s'en sert sans redémarrage.

## Lancer

Depuis `dev/back` :

```bash
export RIVEO_ENV_FILE=/chemin/hors/depot/riveo-local.env
# 1. Les pipelines chargent leurs données (Pena : VELO_PG_DSN=VELO_URI ; fil rouge et Axel : PG_DSN=METROPOLE_URI)
python -m app.sync                    # copie les stations Astuce d'Axel et pose un badge sur chaque station
python -m app.seed --reset            # zones, commerces, offres, utilisateurs et passages de démonstration
python -m uvicorn app.main:app --port 8000
```

Sans les pipelines, pour une démonstration :

```bash
python -m app.seed --reset --real-data C:/Users/<toi>/Downloads   # fichiers de Pena écrits dans velo (D29)
python -m app.seed --reset --demo-pipeline                        # ou des données vélo aléatoires
python -m app.import_gtfs <GTFS.zip>                              # arrêts Astuce depuis un GTFS (D30)
```

Ces deux options écrivent dans le schéma `velo` avec `VELO_URI` ; sans elles, le seed ne touche jamais aux
schémas des pipelines. Les relevés Lovélo générés couvrent 4 semaines et 12 h « à venir » (flux simulé).

Documentation interactive : http://localhost:8000/docs
Console de test : http://localhost:8000/console/ (dossier `console/`, HTML, CSS et JS sans build). Elle reprend
les écrans du mobile (Explorer, fiche de zone, Mon passage, Mes passages, Mes points) branchés sur l'API, et ajoute
des coulisses : compte, **sources de données** (ce que chaque pipeline a chargé, bouton « Synchroniser les
stations »), position GPS simulée, lecture de badge, écran QR de la zone, caisse d'un commerce, journal de chaque
appel. Les coulisses d'administration demandent `RIVEO_ADMIN_KEY` (dans le fichier d'adresses, à coller dans la console).

## Tester

```bash
export RIVEO_ENV_FILE=/chemin/hors/depot/riveo-tests.env   # contient TEST_ADMIN_URL (rôle qui crée bases et rôles)
python -m pytest -q
```

Chaque session reconstruit une base `riveo_test` avec des rôles `test_*`, les vrais schémas des pipelines
(`pipelines/`) et une horloge figée. Si Pena ou Axel changent une colonne lue par Riveo, mettre à jour la copie
dans `pipelines/` : les tests cassent tout de suite.

## Déployer (staging)

| Élément | Valeur |
|---|---|
| Adresse | https://riveo-staging.kete.digital (documentation : `/docs`, base : `/setup/`) |
| Hébergement | Coolify, application `riveo-api-staging`, construite depuis ce `Dockerfile` (dossier `dev/back`) |
| Branche suivie | `JC-backend` |
| Variables | `DATABASE_URL` (rôle `riveo_api`, base `riveo` du projet Neon `ecolocal-staging`), `RIVEO_ADMIN_KEY` ; l'adresse enregistrée par `/setup/` prime et reste sur le volume `/data` |

Les migrations ne tournent pas au démarrage du conteneur : elles s'appliquent depuis un poste avec
`python -m app.migrate` (rôle propriétaire), avant le déploiement qui en a besoin.

## Organisation du code

```text
app/
  main.py            application FastAPI, gestion des erreurs
  config.py          variables d'environnement
  migrate.py         migrations SQL
  setup_db.py        installation de la base partagée (schémas, rôles, droits)
  bootstrap.py       une commande : base, pipelines, remplissage (D32)
  data/dbconfig.py   base utilisée : adresse de la page /setup/, sinon DATABASE_URL
  sync.py            stations Astuce et badges, après chaque chargement des pipelines
  data/sources.py    noms des schémas des pipelines (variables RIVEO_*_SCHEMA)
  data/status.py     état des sources pour la console
  seed.py            données Riveo de démonstration (et données vélo avec --real-data / --demo-pipeline)
  real_data.py       lecture des fichiers réels du pipeline (Lovélo, OpenAgenda, parkings)
  import_gtfs.py     import des arrêts Astuce officiels
  api/               routes HTTP (carte, compte et passages, commerces et administration)
  services/          parcours d'un passage, points et bons (transactions)
  domain/            règles pures : preuves, affluence, rives, paliers, réglages
  data/              requêtes SQL : connexion, carte, affluence
migrations/          003 tables Riveo (schéma riveo)
pipelines/           copies des schémas des pipelines : velo_01/02 (Pena, branche penaclaire), metropole_schema.sql (Axel)
tests/               critères A à G, P (base partagée)
docker-compose.yml   PostgreSQL 17 local, port 5434
```
