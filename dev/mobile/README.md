# RIVÉO Android

POC Kotlin / Jetpack Compose du projet ECOLOCAL. Le mobile fonctionne avec un mock local, sans backend métier.

APK installé et parcours réel QR/NFC validé sur Pixel 9. Voir le [compte rendu des vérifications](docs/verification-poc.md).

## Parcours disponible

- Accueil avec recherche, catégories, visuels locaux et accès direct à la carte.
- Explorer avec bascule liste/carte et filtres de date et de catégorie. Les transports se superposent indépendamment aux événements.
- Mes sorties rassemble les favoris persistants et le journal. Une sortie passe dans « Passées » à son heure de fin. Le cœur ne valide aucun passage.
- Mes points affiche le solde et les crédits. L’icône de profil ouvre les informations de la démo.
- Les six illustrations générées pour le POC sont embarquées dans `drawable-nodpi`. Les [logos vectoriels](branding/README.md) sont reconstitués à partir de la planche.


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
- `ui/RiveoApp.kt` : navigation, validation et portefeuille.
- `ui/screens/` regroupe l’accueil, Explorer, la fiche et Mes sorties.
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

La [direction artistique](docs/direction-artistique.md) décrit les couleurs, la marque et leur application aux écrans.

Identité RIVÉO adaptée à la nouvelle charte transmise le 17 décembre 2026 : bleu `#2B4FFF`, orange `#FF5A1F`, turquoise `#00B7A7`, jaune `#FFD42A`, nuit `#111A31` et craie `#FAFAF6`. Montserrat est embarquée sous licence SIL OFL, conservée dans `licenses/Montserrat-OFL.txt`. Le lettrage RIVÉO est typographique ; le fichier vectoriel original pourra le remplacer. Les motifs de courbes évoquent les deux rives. Le thème s’applique aux écrans existants et à l’aperçu du bus, avec les mêmes parcours et règles de points.

Carte : osmdroid 6.1.20 et tuiles standard OpenStreetMap, avec cache local, User-Agent Riveo et attribution visible. Pas de téléchargement massif ni de préchargement hors ligne. Le choix du moteur/fournisseur de carte pourra être revu pour une version de production.

QR : ZXing Android Embedded 4.3.0, lecteur embarqué sans dépendance à un téléchargement de modèle. NFC : API native Android en reader mode.

Références : [osmdroid](https://github.com/osmdroid/osmdroid), [politique des tuiles OSM](https://operations.osmfoundation.org/policies/tiles/), [ZXing Embedded](https://github.com/journeyapps/zxing-android-embedded).

## Aperçu graphique du bus

Un écran isolé, disponible uniquement en debug, permet de comparer le rendu de la jauge à plusieurs niveaux en complément des bus sur les cartes et les fiches.

```bash
adb shell am start -n fr.ecolocal.riveo.debug/fr.ecolocal.riveo.BusPreviewActivity
```

Un curseur et quatre raccourcis font varier le niveau. Trois échantillons fixes montrent une zone calme, une affluence soutenue et un pic. La jauge et le calcul des points utilisent les mêmes seuils de démonstration.

Le composant `ui/components/AffluenceBus.kt` dessine un bus vu de face avec un effet de relief, des rétroviseurs, un pare-brise teinté, des phares et des pneus. Le pare-brise se remplit selon l’affluence et affiche le nombre de passages dans la zone. Les multiplicateurs et leurs seuils sont gradués à côté du bus. Il s’agit d’un indicateur d’activité de la zone ; ce compteur ne mesure pas les voyageurs à bord.

Dans `ZoneTraffic`, les seuils inclusifs de 0, 250, 600 et 1 000 passages correspondent aux multiplicateurs ×1 à ×4. Le remplissage est animé lors d’un changement de valeur, sans animation permanente ni fichier 3D externe.
