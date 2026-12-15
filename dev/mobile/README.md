# Riveo Android

POC Kotlin / Jetpack Compose du projet ECOLOCAL. Le mobile fonctionne avec un mock local, sans backend métier.

APK installé et parcours réel QR/NFC validé sur Pixel 9. Voir le [compte rendu des vérifications](docs/verification-poc.md).

## Parcours disponible

- Carte OpenStreetMap : déplacement, zoom, recentrage, filtres événements / bus / métro / Lovélo et recherche par nom, lieu ou quartier.
- Cinq événements fictifs sur les deux rives, datés d’aujourd’hui ou demain ; nom, date et heure mis en avant.
- Fiche événement : zone, affluence simulée, multiplicateur et transports proches avec informations fictives.
- Confirmation du passage par lecture réelle d’un QR code quelconque.
- Validation du transport par détection réelle d’un tag ou d’une carte NFC quelconque compatible avec le téléphone.
- Les deux lectures sont rattachées à la session sélectionnée, dans l’ordre souhaité. Le contenu du QR et du tag n’est pas vérifié ni conservé.
- Crédit unique par événement de démonstration ; multiplicateur figé à la création du passage, solde et historique conservés après fermeture.
- Réinitialisation de la démonstration depuis « Mes points », avec confirmation.

La participation à l’événement n’est pas vérifiée. Le QR tient lieu de confirmation de présence dans la zone pour le scénario POC. Les points et multiplicateurs ne constituent pas des règles métier définitives. Les bons d’achat ne sont pas implémentés.

## Lancer et compiler

Prérequis : JDK 17, SDK Android 36 et Build Tools installés. Ouvrir ce dossier dans Android Studio, ou créer `local.properties` avec `sdk.dir=/chemin/vers/android-sdk`.

```bash
./gradlew assembleDebug
./gradlew testDebugUnitTest lintDebug
```

Windows : remplacer `./gradlew` par `gradlew.bat`.

APK : `app/build/outputs/apk/debug/app-debug.apk`.

```bash
adb install -r app/build/outputs/apk/debug/app-debug.apk
adb shell am start -n fr.ecolocal.riveo.debug/fr.ecolocal.riveo.MainActivity
```

Pour lancer les tests sur un téléphone connecté :

```bash
./gradlew connectedDebugAndroidTest
```

Si ADB est accessible uniquement côté Windows/WSL, compiler avec `./gradlew assembleDebugAndroidTest`, installer les deux APK avec ADB Windows puis exécuter :

```bash
adb shell am instrument -w fr.ecolocal.riveo.debug.test/androidx.test.runner.AndroidJUnitRunner
```

## Structure et branchement du backend

- `domain/Models.kt` : modèles, interface `RiveoRepository` et règle de crédit.
- `data/mock/DemoCatalog.kt` : événements, arrêts, stations et affluence fictifs.
- `data/mock/MockRiveoRepository.kt` : journal local persistant ; solde dérivé des passages crédités.
- `ui/RiveoViewModel.kt` : état et actions exposés aux écrans.
- `ui/RiveoApp.kt` : carte, fiches, validation, passages et portefeuille.
- `ui/screens/RiveoMap.kt` : carte OSM native via osmdroid.
- `MainActivity.kt` et `platform/` : intégration caméra et lecteur NFC Android.

Le mock est injecté dans `MainActivity`. Une implémentation du repository adaptée au contrat du backend remplacera ce point de composition. Les autorisations et règles de crédit devront alors être prises en charge côté serveur.

Le fond OSM nécessite Internet ; les données métier et le portefeuille restent locaux. La caméra est demandée au lancement du scan. Le NFC est optionnel pour l’installation ; un état explicite est affiché si le matériel est absent ou désactivé. L’écoute NFC est limitée à l’écran de lecture et suspendue lorsque l’activité passe en arrière-plan.

## Démonstration sur téléphone

1. Ouvrir un événement depuis sa carte ou son marqueur « E ».
2. Toucher « Valider mon passage » en bas de la fiche.
3. Toucher « Scanner le QR code », autoriser la caméra et scanner un QR.
4. Toucher « Lire ma carte NFC » et approcher un tag/carte détectable pendant l’attente.
5. Vérifier le gain, puis « Voir mes points ».
6. Fermer et rouvrir l’application : le crédit doit être conservé, sans doublon.

Les deux lectures peuvent être réalisées dans l’ordre inverse. Les tests de persistance utilisent un espace de stockage distinct et ne réinitialisent pas les points de la démonstration.

## Identité et bibliothèques

Palette issue de la charte locale dans `ref/` (ignoré par Git). Inter est embarquée sous licence SIL OFL, conservée dans `licenses/Inter-OFL.txt`. Articulat CF et le fichier vectoriel du logo ne sont pas fournis ; le POC utilise Inter et un lettrage Riveo.

Carte : osmdroid 6.1.20 et tuiles standard OpenStreetMap, avec cache local, User-Agent Riveo et attribution visible. Pas de téléchargement massif ni de préchargement hors ligne. Le choix du moteur/fournisseur de carte pourra être revu pour une version de production.

QR : ZXing Android Embedded 4.3.0, lecteur embarqué sans dépendance à un téléchargement de modèle. NFC : API native Android en reader mode.

Références : [osmdroid](https://github.com/osmdroid/osmdroid), [politique des tuiles OSM](https://operations.osmfoundation.org/policies/tiles/), [ZXing Embedded](https://github.com/journeyapps/zxing-android-embedded).
