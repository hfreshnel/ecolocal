# Décisions et hypothèses du backend Riveo

Chaque règle ci-dessous est appliquée dans le code. Les valeurs chiffrées sont des **réglages de
départ** (`app/domain/rules.py`), pas des règles étudiées : elles se changent à un seul endroit.

## 1. Ce qui est récompensé

| # | Décision | Raison |
|---|---|---|
| D1 | La récompense porte sur la **présence dans une zone**, après un **déplacement éligible**. | Le concept de l'agence interdit de conditionner la récompense à un événement (pas de promotion d'événements privés). |
| D2 | Les **événements orientent** : ils sont rattachés à la zone la plus proche (dans son rayon) et affichés, mais aucun billet n'est lu. | Garde l'idée « orienter vers les événements » sans contredire D1. Un billet d'organisateur n'a pas de format commun et ne se vérifie pas. |
| D3 | Une zone = un centre, un rayon (500 m par défaut), une rive, des points de base (100 par défaut). | Simple à expliquer et à vérifier par GPS. |

## 2. Les preuves

| # | Décision | Ce que ça prouve vraiment |
|---|---|---|
| D4 | **Ordre imposé** : preuve de transport, puis preuve de présence, dans un délai de 60 min. | Le déplacement précède l'arrivée. |
| D5 | **Preuve de transport = tag NFC signé** posé à un arrêt de bus, de métro ou à une borne Lovélo. Chaque lecture donne `(tag_id, compteur, signature)` ; la signature est un AES-CMAC de `uid ‖ compteur` avec la clé du tag ; le compteur doit être strictement croissant (une lecture rejouée est refusée). | Que la personne était **à l'arrêt** avec le téléphone, pas qu'elle a payé ni voyagé. C'est un **indice**. Modèle inspiré des puces NTAG 424 DNA (« SUN »), simplifié : pas de dérivation de clé de session. |
| D6 | **Preuve de présence = QR tournant + GPS**. Un écran dans la zone affiche `riveo:zone:<id>:<code>` ; le code vaut `HMAC-SHA256(secret_zone, "<id>:<fenêtre>")` sur des fenêtres de 30 s (la fenêtre précédente est acceptée). Le GPS doit être dans le rayon de la zone (+ 50 m de tolérance). | Une photo du QR expire en 30 à 60 s ; il faut être dans la zone. Le GPS reste falsifiable : c'est un indice. |
| D7 | Les tags et l'écran sont **simulés** pour le POC par des routes d'administration (`/admin/tags/{id}/tap`, `/admin/zones/{id}/display-code`), protégées par une clé. | Aucun tag ni écran physique n'existe encore. |
| D8 | **Lien du compte Lovélo : non implémenté.** Les données Lovélo publiques (GBFS) sont anonymes ; relier un compte exige un accord avec l'opérateur. Les bornes Lovélo reçoivent un tag (D5), ce qui couvre le trajet à vélo au même niveau d'indice. | Ne rien simuler qui ferait croire à une intégration inexistante. |
| D9 | Cible après partenariat : validations Astuce de l'exploitant et trajets Lovélo de l'opérateur, qui remplaceraient D5 par une vraie preuve. | Hypothèse « partenariat acquis » du scénario. |

## 3. Le multiplicateur

| # | Décision |
|---|---|
| D10 | **Indice d'affluence d'une zone** = arrivées de vélos Lovélo dans les stations de la zone sur les 60 dernières minutes, comparées à la moyenne du **même créneau, même jour de la semaine, sur les 4 semaines précédentes**. Une arrivée = une hausse du nombre de vélos entre deux relevés d'une station. Lissage : `indice = (arrivées + 2) / (référence + 2)`, pour éviter les divisions par presque zéro. |
| D11 | Paliers : indice < 1,2 → ×1 « habituelle » ; < 1,8 → ×2 « soutenue » ; sinon ×3 « forte ». **Et** il faut au moins 5 arrivées de plus que la référence pour dépasser ×1 : sur les données générées, 4 vélos au lieu de 1,2 donnaient un indice de 1,9, du bruit et non une foule (constaté le 16/12 : 7 zones sur 13 à ×3 sans cette règle). |
| D12 | Si la zone n'a pas de station, si aucun relevé récent n'existe (données de plus de 60 min) ou si moins de 2 semaines de référence existent : affluence « inconnue », ×1. Jamais de multiplicateur inventé. |
| D13 | **Bonus « autre rive » +1** quand l'arrêt de la preuve de transport est sur l'autre rive que la zone. Sert l'objectif « coopération des deux rives ». La rive d'un point est calculée par une ligne approchée de la Seine dans Rouen (`app/domain/geo.py`) : approximation à remplacer par un vrai tracé. |
| D14 | Le palier d'affluence est **figé à l'ouverture du passage** (ce que la personne a vu en choisissant la zone) ; le bonus de rive est figé à la preuve de transport. Multiplicateur final = palier + bonus (max 4). Points = points de base × multiplicateur. |
| D15 | Les passages Riveo **ne comptent pas** dans l'affluence : un groupe ne peut pas gonfler son propre multiplicateur. |

## 4. Anti-abus

| # | Règle | Valeur |
|---|---|---|
| D16 | Un seul passage crédité par personne, par zone et par jour (jour de Paris). | 1 |
| D17 | Plafond de passages crédités par personne et par jour. | 3 |
| D18 | Un passage ouvert expire sans preuve complète. | 3 h |
| D19 | Ouvrir un passage pour une zone déjà ouverte renvoie le même passage (pas de doublon). | — |

## 5. Comptes, points et bons

| # | Décision |
|---|---|
| D20 | **Identité anonyme** pour le POC : `POST /users` renvoie un jeton secret, conservé sur le téléphone, envoyé en `Authorization: Bearer`. Seule son empreinte SHA-256 est stockée. Pas d'e-mail, pas de mot de passe, donc pas d'écran de connexion. Des comptes avec e-mail exigeraient : mot de passe oublié, conditions acceptées, mot de passe saisi deux fois, bouton afficher/masquer. |
| D21 | Les points sont un **journal** (`points_ledger`) : crédits de passages, débits de bons. Le solde est la somme ; il ne peut pas devenir négatif (verrou sur la ligne de l'utilisateur pendant l'émission d'un bon). |
| D22 | **Bons d'achat** : un commerce partenaire publie des offres (valeur en euros, coût en points). Une personne échange ses points contre un bon à code unique, valable 30 jours. Le commerce encaisse le bon avec sa clé (`X-Merchant-Key`) ; un bon s'encaisse une fois, seulement chez le commerce de l'offre. |
| D23 | Valeur, financement des bons et sélection des commerces : non tranchés par le projet ; les offres générées sont fictives. |

## 6. Données et infrastructure

| # | Décision |
|---|---|
| D24 | *(Remplacée par D31.)* Une seule base PostgreSQL : le schéma du pipeline vélo de Pena + les tables Riveo (`003`). L'API **lit** les tables du pipeline et n'y écrit jamais (droits SQL en lecture seule). |
| D25 | Les arrêts de bus et de métro n'étant pas encore en base dans le pipeline, la table `transit_stops` les accueille ; le pipeline GTFS pourra la remplir. |
| D26 | Bases Neon, organisation Kete : `ecolocal` (production, branche `main` seule) et `ecolocal-staging` (branche `main` pour les essais, branche `tests` vidée par la suite de tests). 0,25 CU. Adresses dans `.secrets/kete/`, jamais dans le dépôt. |
| D27 | La base peut dormir : `/health` ne touche pas la base (`/health/db` la vérifie), aucune tâche planifiée, aucune boucle. Une connexion est ouverte par requête via le pooler Neon. |
| D28 | Données de test **générées** (`python -m app.seed`) en attendant les données réelles : stations, relevés Lovélo toutes les 15 min sur 4 semaines avec des pics pendant les événements, événements, arrêts, tags, utilisateurs, passages, commerces, offres et bons. |
| D29 | **Données réelles du pipeline (Pena, 15/12)** chargées par `python -m app.seed --reset --real-data <dossier>` : 129 stations Lovélo (GBFS 2.3, toutes virtuelles, le badge est donc posé sur un panneau), 740 événements OpenAgenda et leurs 3 495 dates, 1 283 parkings vélo publics. Les événements « en ligne seulement » sont écartés ; le statut suit OpenAgenda (**6 = annulé**, alors que le commentaire du schéma de Pena dit 5 : à corriger chez Pena). Restent **simulés** : l'historique des relevés Lovélo (4 semaines, parti du vrai relevé, avec des hausses autour des vrais événements de moins de 6 h ; un seul relevé ne donne aucune référence), les arrêts de bus et de métro, les utilisateurs, passages, commerces et bons. |
| D30 | **Arrêts Astuce** : `python -m app.import_gtfs <GTFS>` remplace les arrêts générés par les stations officielles (une par `parent_station`, comme `transport.stops.station_id` du schéma d'Axel), avec leurs lignes et un badge signé chacune. À lancer dès réception des fichiers d'Axel. Les arrêts générés déjà utilisés par des passages restent pour l'historique ; leurs badges sont désactivés. |
| D31 | **Une base partagée par les pipelines et l'API**, chargée directement par les pipelines (jusqu'à 15 Go). Une seule base PostgreSQL 17, découpée en schémas : `public`, `transport`, `realtime`, `simulation`, `analytics` (fil rouge et Axel, rôle `etl_metropole`), `velo` (Pena, rôle `etl_velo`, dont les tables sans préfixe y arrivent par son `search_path`), `riveo` (API). Une base plutôt que deux : l'API croise stations, événements et arrêts dans une même requête. Les pipelines ne changent que leur adresse de connexion. Riveo ne crée **aucune** clé étrangère, vue ni index sur les tables des pipelines (le fil rouge fait `DROP TABLE … CASCADE`) ; il les lit par des privilèges par défaut. Sources retenues : Lovélo, événements et parkings depuis `velo` ; arrêts et lignes depuis `transport` (copiés dans `riveo.transit_stops` par `python -m app.sync`) ; compteurs vélo depuis `public` (ajoutés aux arrivées Lovélo dans l'affluence D10). Installation : `python -m app.setup_db`. Base de test : locale (Docker ou binaires) ; volume complet : serveur Coolify (ton PC n'a que 2,7 Go libres). Neon reste pour l'ancien staging : 15 Go dépasse ce qui y est prévu (écart à la règle Kete n° 1, pour le test seulement). |
| D32 | **N'importe quelle base, branchée depuis une page, préparée par une seule commande.** `python -m app.bootstrap --admin-url URL --env-out FICHIER` va d'un PostgreSQL vide à une base remplie : base, rôles, schémas et migrations (`setup_db`), puis les pipelines eux-mêmes, lancés sans modification depuis leurs branches (worktrees dans `.pipelines/`, un virtualenv commun) avec leur seule adresse : pipeline vélo (`etl.run_velo`), compteurs du fil rouge, GTFS Astuce (collecte, nettoyage, chargement), un cycle temps réel ; la fréquentation simulée (l'essentiel des 15 Go, que l'API ne lit pas) seulement avec `--with-simulation` ; enfin Riveo (zones, badge par station, démonstration). Sans clé OpenAgenda, `--real-data` reprend les fichiers déjà collectés. Rejouable (les tables d'un pipeline ne sont créées qu'une fois ; relancer `setup` change les mots de passe). La page `/setup/` (clé admin) teste puis enregistre l'adresse `DATABASE_URL` : elle prime sur la variable d'environnement, vit dans `RIVEO_STATE_DIR` (volume `/data` sur Coolify, jamais dans le dépôt) et s'applique sans redémarrage. Une adresse injoignable, ou sans schéma `riveo` inscriptible, est refusée. Staging : base `riveo` du projet Neon `ecolocal-staging`, remplie par cette commande (étapes `setup,riveo` et fichiers réels du pipeline vélo). |
