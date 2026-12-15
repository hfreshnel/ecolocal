# Plan de développement du POC mobile Riveo

État au 15 décembre 2026 : lots 1 à 6 implémentés en mock ; compilation, tests et parcours réel QR/NFC vérifiés sur Pixel 9 pour le lot 7. Voir le [compte rendu des vérifications](verification-poc.md) pour les limites des essais. Les choix effectifs et les commandes sont documentés dans le [guide mobile](../README.md).

## Périmètre retenu

Application Android Kotlin / Jetpack Compose, utilisable sans backend métier grâce à un repository mock local.

- Carte OpenStreetMap centrée sur la Métropole Rouen Normandie.
- Événements : nom, date et heure visibles en priorité.
- Transports : arrêts métro/bus et stations Lovélo, avec disponibilités fictives.
- Affluence de la zone de l’événement et multiplicateur associé, fournis par le mock.
- Lecture réelle d’un QR code quelconque : confirmation de passage dans la zone de l’événement sélectionné pour la démonstration.
- Lecture réelle d’un tag ou d’une carte NFC détectable quelconque : validation du transport pour la démonstration.
- Attribution des points lorsque les deux lectures sont réalisées pour la même session de validation.

Le partenariat avec le réseau de transport est une hypothèse acquise du scénario. Aucun contrôle du contenu du QR code, du titre de transport ou de son authenticité n’est prévu pour ce POC. La participation à un événement n’est pas vérifiée. Le QR confirme conventionnellement le passage dans sa zone ; aucun contrôle GPS supplémentaire n’est requis.

Le backend, la collecte, l’authentification, les comptes multiples, les itinéraires et la conversion en bons ne font pas partie de cette première réalisation mobile.

## Architecture et mock

- `domain/` : modèles, interfaces de repositories et logique d’une session de validation.
- `data/mock/` : événements, zones, transports, affluence, points et historique fictifs ; persistance locale de la démonstration.
- `ui/` : navigation, écrans Compose, ViewModels et StateFlow.
- `platform/` : adaptateurs Android pour caméra/QR et lecture NFC, liés au cycle de vie des écrans.

Le mobile dépend d’interfaces de repositories. Une composition centrale injecte leur implémentation mock ; l’arrivée du backend permettra de fournir une implémentation HTTP sans modifier les écrans. Les modèles mobiles seront adaptés au contrat fourni par l’équipe backend.

Dans Kwabo, le code consulté sépare les écrans et les appels dans `src/api/`. Aucun mock applicatif dédié n’a été identifié dans les fichiers consultés ; on retient cette séparation plutôt que de présumer de son fonctionnement.

La carte peut nécessiter Internet pour son fond. Le mock supprime la dépendance au backend métier, pas celle au fournisseur de tuiles cartographiques.

## Ordre de réalisation

| Lot | Travail | Résultat vérifiable |
|---|---|---|
| 1 — Socle et identité | Thème Riveo, navigation Carte / Mes points, modèles et repository mock, fixtures datées relativement au jour de démonstration | L’application démarre sans backend avec des données cohérentes et le thème Riveo |
| 2 — Carte | Intégration cartographique OSM, attribution, marqueurs distincts, filtres événements / bus / métro / Lovélo, sélection d’un marqueur | Déplacement et zoom ; affichage des événements et des transports ; nom, date, heure accessibles à la sélection |
| 3 — Fiche et parcours | Fiche en panneau inférieur : événement, zone, affluence, multiplicateur, points et transports proches ; lancement d’une session | Une session est explicitement rattachée à l’événement et à sa zone |
| 4 — QR code | Caméra, permission, lecture QR, retour à la session, confirmation visuelle | Un QR quelconque valide le passage ; annulation et refus de permission gérés |
| 5 — NFC | Reader mode Android, attente de lecture, détection, confirmation, arrêt de l’écoute à la sortie | Un tag détectable valide le transport ; NFC absent ou désactivé signalé ; QR et NFC possibles dans les deux ordres |
| 6 — Points | Combinaison des deux validations, multiplicateur mock figé lors de la création de session, crédit unique, solde et historique persistés | Aucun crédit avant les deux validations ; un seul crédit par session ; nouveau scan ou redémarrage sans double attribution |
| 7 — Démonstration | Scénarios d’affluence, réinitialisation de la démo, états vides/erreurs, tests et APK | Parcours complet reproductible sur téléphone Android avec caméra et NFC |

Chaque lot doit laisser un parcours utilisable avant de passer au suivant. Les lots 4 et 5 incluent un essai sur téléphone avant la finition visuelle du parcours.

## Écrans

1. **Carte** : événements et transports ; filtres ; accès au solde.
2. **Fiche événement / zone** : nom, date, heure, affluence et multiplicateur, transports proches, bouton de validation du passage.
3. **Validation** : état QR et état NFC, accès aux lecteurs, progression et confirmation des points.
4. **Mes points** : solde et historique des crédits.

Le scan est lancé depuis une fiche : le QR quelconque est ainsi associé à la zone choisie dans le scénario mock, sans analyser son contenu.

## Charte graphique

Référence locale non versionnée : `../ref/RIVEO.jpg`.

- Forêt `#12372A` : identité et texte principal.
- Végétal `#4CAF7A`, citron `#DBF36A`, corail `#FF7A6B`, lavande `#C9B6FF`, ciel `#8ED1FC`, ivoire `#FAF8F2` : palette de la charte.
- Événements en corail, bus en ciel, métro en lavande, vélo en citron ; icônes et libellés complètent les couleurs.
- Formes arrondies et courbes organiques ; accents corail.
- Articulat CF pour les titres si un fichier de police utilisable est fourni ; Inter pour les textes. Prévoir une police système de remplacement pour ne pas bloquer le développement.

## Choix techniques à intégrer

- Cartographie retenue pour le POC : osmdroid intégré dans Compose et tuiles OSM standard, avec cache, User-Agent dédié et attribution. Le choix initial MapLibre a été remplacé pour réduire le travail d’intégration dans le créneau du POC.
- QR retenu pour le POC : ZXing Android Embedded, limité au format QR et embarqué dans l’application. Le choix initial CameraX / ML Kit a été remplacé pour disposer immédiatement d’un écran de scan autonome.
- NFC : API Android `NfcAdapter.enableReaderMode`, lecture active uniquement sur l’écran concerné, NFC optionnel dans le manifeste pour permettre l’installation sans ce matériel.
- Persistance locale : session, solde et historique enregistrés de manière cohérente ; reprise après recréation de l’activité ou redémarrage.

Références : [MapLibre](https://maplibre.org/maplibre-compose/), [ML Kit Android](https://developers.google.com/ml-kit/vision/barcode-scanning/android), [NfcAdapter](https://developer.android.com/reference/android/nfc/NfcAdapter).

## Scénarios et vérification

Le jeu fictif contient plusieurs événements et zones sur les deux rives, des arrêts bus/métro et des stations Lovélo. Les multiplicateurs et points de base sont configurables dans les fixtures : leurs valeurs sont des paramètres de démo, pas des règles métier validées.

Vérifier en priorité :

- QR seul et NFC seul : aucun crédit.
- QR puis NFC, ou NFC puis QR : crédit unique avec le multiplicateur de la session.
- Lectures répétées et reprise après redémarrage : aucun doublon de crédit.
- Changement d’événement : aucune réutilisation involontaire des validations d’une autre session.
- Caméra refusée, NFC absent/désactivé, carte sans réseau : états compréhensibles et possibilité de réessayer.
- Lisibilité du nom, de la date, de l’heure et du multiplicateur sur téléphone.

Prérequis de compilation : JDK 17 et SDK Android 36. Leur configuration et un premier build debug sont à vérifier au début du lot 1. Les lectures QR et NFC doivent être validées sur un téléphone physique ; les tests du mock ne les remplacent pas.
