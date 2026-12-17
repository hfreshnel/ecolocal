# ECOLOCAL — RIVÉO

Projet de plateforme citoyenne pour la Métropole Rouen Normandie, conçu dans le cadre d’une réponse à un appel d’offres pédagogique.

## Concept retenu par notre agence

ECOLOCAL permet aux citoyens de gagner des points en se rendant dans des zones de la Métropole en transports en commun ou avec les vélos Lovélo. La plateforme vérifie leur présence dans la zone, sans vérifier leur participation à un événement. Ces points peuvent être convertis en bons d’achat utilisables dans des commerces alternatifs partenaires.

Des multiplicateurs de points sont appliqués aux utilisateurs ECOLOCAL éligibles présents dans la zone en fonction de l’affluence locale. Les passages vélo et les validations Astuce doivent servir d’indicateurs de cette affluence, que les personnes comptées participent ou non à un événement. Le sens de variation du multiplicateur, ses seuils et son mode de calcul restent à définir.

La récompense porte sur la présence dans une zone et le déplacement avec un mode de transport éligible. Elle n’est conditionnée ni à l’entrée ni à la participation à un événement. Ce choix répond à la contrainte exprimée par l’agence : la municipalité ne doit pas faire la promotion d’événements privés par ce dispositif.

Le parcours envisagé est le suivant :

1. Identifier une zone de la Métropole sur la plateforme.
2. S’y rendre en transports en commun ou avec Lovélo.
3. Faire valider sa présence dans la zone et son déplacement éligible pour gagner des points.
4. Bénéficier du multiplicateur lié à l’affluence de la zone.
5. Convertir ses points en bons d’achat dans les commerces alternatifs partenaires.

Ce concept est décidé par l’agence. Les modalités de validation des déplacements et de la présence, ainsi que les règles d’attribution et de conversion des points, restent à préciser.

## Objectifs du projet

Le brief de la Métropole fixe trois objectifs :

- Favoriser la coopération entre les deux rives.
- Encourager l’engagement des habitants.
- Inciter les commerces et les services à adopter des engagements responsables.

À ces objectifs s’ajoute la valorisation des données publiques de la Métropole. Le concept proposé relie la présence dans les zones de la Métropole, les déplacements en transports en commun ou à vélo et la consommation dans les commerces partenaires.

## Données et usages envisagés

| Source | Apport envisagé pour ECOLOCAL | État dans ce dépôt |
|---|---|---|
| OpenAgenda | Contextualiser les zones susceptibles d’être fréquentées à partir des dates et lieux des événements, sans conditionner les récompenses à leur participation | Collecteur et traitements repris du fil rouge |
| Comptages vélo | Mesurer les passages vélo pour contribuer à l’indicateur d’affluence des zones | Chargement et analyses SQL repris du fil rouge |
| Lovélo — GBFS | Localiser les stations et consulter les vélos et places disponibles | Intégration à réaliser |
| Astuce — GTFS / GTFS-RT | Informer sur les arrêts, lignes, horaires et informations en temps réel disponibles | Intégration à réaliser |
| Validations Astuce | Mesurer les validations par arrêt, ligne et créneau horaire pour contribuer à l’indicateur d’affluence des zones | Accès, granularité, historique et fréquence de mise à jour à confirmer auprès de la Métropole |
| Référentiels géographiques, dont la BAN | Rapprocher les adresses et les lieux | Outils de rapprochement repris du fil rouge |
| Acteurs ESS et commerces alternatifs partenaires | Constituer l’annuaire et identifier les commerces acceptant les bons | Source, critères et modalités de gestion à définir |

Les données agrégées de comptage et de validation servent à caractériser l’affluence de la zone, sans chercher à rattacher les personnes comptées à un événement. Les validations Astuce ne sont pas fournies par les seules données GTFS / GTFS-RT décrites ici : leur accès doit être confirmé séparément. Les descentes et le nombre exact de personnes à bord ne sont pas nécessaires à cet usage.

Ces données ne suffisent pas à prouver la présence d’un utilisateur ECOLOCAL dans une zone ou son utilisation d’un transport éligible : ces vérifications nécessitent des mécanismes dédiés, encore à définir.

L’indice du fil rouge compare les passages vélo pendant un événement aux mêmes créneaux des quatre semaines précédentes. Il ne mesure pas directement le nombre de participants, leur mode de transport ni l’effet causal de l’événement. Cette comparaison peut servir de piste pour construire un indicateur d’affluence locale. Son adaptation aux zones ECOLOCAL et aux validations Astuce reste à définir ; elle ne constitue pas à ce stade une règle de calcul des multiplicateurs.

## Points à préciser

- Délimitation des zones et modalités de validation de la présence des utilisateurs dans ces zones.
- Validation de l’utilisation des transports en commun ou de Lovélo et règles d’attribution des points.
- Accès aux validations Astuce par arrêt, ligne et créneau horaire.
- Définition de l’affluence locale à partir des comptages vélo et des validations Astuce, seuils et calcul des multiplicateurs.
- Conversion des points en bons : valeur, conditions d’utilisation et durée de validité.
- Définition et sélection des commerces alternatifs partenaires.
- Financement des bons et modalités de prise en charge par les partenaires.
- Données personnelles nécessaires, consentement et prévention des abus.
- Périmètre du POC et critères de réussite.

## Développement du POC Riveo

L’application s’appelle **RIVÉO**. Son backend et son application Android sont regroupés dans [`dev/`](dev/README.md). Le mobile utilise Kotlin / Jetpack Compose avec une séparation en couches `domain`, `data` et `ui` ; le backend utilise Python / FastAPI. Les travaux de collecte restent séparés à la racine.

## État du dépôt

Le dépôt contient actuellement le socle de collecte et de traitement récupéré du projet SQL « Les événements font-ils bouger la Métropole ? ». Un POC mobile Riveo est disponible dans [`dev/mobile/`](dev/mobile/README.md), avec carte, données simulées, lectures QR/NFC et points persistants. Les comptes utilisateurs, les bons d’achat et le raccordement au backend restent à développer.

```text
dev/            Backend et application Android Riveo
collecte/       Collecte OpenAgenda et référentiel BAN
chargement/     Chargement et profilage des comptages vélo
transform/      Nettoyage des événements
etl/            Pipeline, contrôles qualité et export/publication
sql/            Schéma et analyses du fil rouge
tests/          Tests repris du fil rouge
docs/           Documentation technique du fil rouge
data/           Données locales, ignorées par Git
logs/           Journaux locaux, ignorés par Git
documents_locaux/  Brief et fiche catalogue, ignorés par Git
```

Les scripts SQL, les documents techniques et la configuration Docker conservent des noms et des hypothèses du fil rouge. Ils devront être adaptés aux besoins retenus pour ECOLOCAL. Les données collectées et l’historique Git du fil rouge n’ont pas été copiés.

## Installation du socle Python

Depuis la racine du dépôt, avec Python 3.11 ou supérieur :

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Sous Windows PowerShell, activer l’environnement avec `.venv\Scripts\Activate.ps1`.

Un fichier `.env` local a été récupéré avec les scripts. Pour une nouvelle installation, créer ce fichier à partir de `.env.example` puis renseigner les paramètres nécessaires :

```bash
cp .env.example .env
```

Cette commande est destinée aux installations sans `.env` existant. Ne pas écraser un fichier déjà renseigné.

- `OA_KEY` : clé pour la collecte OpenAgenda.
- `PG_DSN` : connexion PostgreSQL.
- `HF_TOKEN` : jeton requis uniquement pour une publication sur Hugging Face.

Le fichier `.env` est ignoré par Git. Ne jamais versionner de clés ou de jetons.

Le fichier `docker-compose.yml` fournit PostgreSQL 17 sur le port local 5432, avec la base `metropole` et le conteneur `fil-rouge-pg`. Vérifier que ce port est disponible avant de lancer :

```bash
docker compose up -d
```

Cette commande démarre la base ; elle ne lance pas la plateforme ECOLOCAL ni les traitements de données.

Pour lancer les tests du socle :

```bash
pytest -q
```

L’exécution complète des traitements n’a pas été revalidée dans ce nouveau dépôt.

## Livrables et interlocutrices

L’appel d’offres demande un concept argumenté, un POC et un dossier de cadrage du projet.

- Annabelle Germain : coordinatrice du projet au sein de la Direction du Développement Économique.
- Lydia Sy : responsable du Service Informatique.
- Élus de la Métropole : validation du projet.

Le brief prévoit les présentations du concept le 14 décembre, du cahier des charges le 15 décembre, puis du POC et du cadrage complet le 17 décembre. La fiche catalogue mentionne également une restitution liée à l’ingestion le 18 janvier ; l’articulation de ces échéances reste à confirmer.

## Usage de l’IA

Une assistance IA a été utilisée pour reformuler le contexte et documenter le concept communiqué par l’agence dans ce README. Les règles encore ouvertes sont présentées comme telles et devront être définies par l’équipe.
