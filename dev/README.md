# Riveo — POC

Riveo est le nom de l’application du projet ECOLOCAL. Le travail de développement est regroupé ici ; la collecte des données reste à la racine du dépôt et est prise en charge séparément.

## Architecture

- `back/` : API Python FastAPI, organisée en routes, domaine et accès aux données.
- `mobile/` : application Android Kotlin + Jetpack Compose, organisée en couches `domain` / `data` / `ui`, avec ViewModel et StateFlow.

Le domaine porte les modèles et les règles sans dépendre de l’interface ou des sources de données. Les repositories isolent les accès aux données. Le backend devra porter les règles faisant autorité pour les points et les bons.

Ce premier socle expose `GET /health`. Le mobile affiche un accueil Riveo et vérifie la connexion au backend. Les zones, la présence, les déplacements, les multiplicateurs, les comptes et les bons ne sont pas encore implémentés. Aucun connecteur de collecte n’est ajouté ici.

## Backend

Depuis la racine du dépôt :

```bash
source .venv/bin/activate
pip install -r dev/back/requirements.txt
python -m uvicorn app.main:app --app-dir dev/back --host 0.0.0.0 --port 8000 --reload
```

Documentation interactive : http://localhost:8000/docs

Test de disponibilité : `curl http://localhost:8000/health`

Le backend n’utilise pas encore de base de données ni le `.env` du pipeline.

## Mobile Android

Ouvrir `dev/mobile` dans Android Studio. Installer un JDK 17 et les composants Android SDK 36. Les versions Gradle, Kotlin et Compose sont définies dans les fichiers de configuration du projet.

Créer `dev/mobile/local.properties` avec `sdk.dir=/chemin/vers/le/sdk` si nécessaire. Ce fichier est ignoré par Git.

```bash
cd dev/mobile
./gradlew assembleDebug
```

Sous Windows : `gradlew.bat assembleDebug`.

L’émulateur Android accède au backend de la machine hôte via `http://10.0.2.2:8000/`. Pour un téléphone physique connecté au même réseau, remplacer cette URL par celle de la machine dans `app/build.gradle.kts` (`buildConfigField` du type `debug`). Le HTTP local est autorisé uniquement dans la variante debug. La variante release utilise une URL HTTPS à configurer avant distribution.

Identifiant Android provisoire : `fr.ecolocal.riveo` (`.debug` pour la variante debug).

## Fonctionnement métier retenu

Les utilisateurs gagnent des points en se rendant dans des zones avec un transport éligible. La présence dans la zone est à vérifier ; la participation à un événement n’est pas demandée. L’affluence locale, mesurée à partir des données disponibles, détermine les multiplicateurs. Les points sont convertibles en bons dans les commerces alternatifs partenaires. Les seuils et mécanismes de vérification restent à définir.
