# Direction artistique RIVÉO

Référence : nouvelle planche graphique transmise par l’agence le 17 décembre 2026. Elle s’applique aux écrans mobiles existants et à l’aperçu du bus. Les parcours, les données mockées et les règles de points sont conservés.

## Palette et usages

| Couleur | Valeur | Usage principal |
|---|---|---|
| Bleu | `#2B4FFF` | Actions principales, navigation sélectionnée, filtres, carrosserie du bus |
| Orange | `#FF5A1F` | Action de validation du passage, événements sur la carte, repère d’affluence |
| Turquoise | `#00B7A7` | États confirmés, métro et progression dans le pare-brise |
| Jaune | `#FFD42A` | Points, palier atteint, vélos et accents |
| Nuit | `#111A31` | Texte principal, panneaux de solde, contours |
| Craie | `#FAFAF6` | Fond de l’application |

Les teintes claires dérivées servent aux catégories et surfaces secondaires. Les marqueurs sont distingués par une lettre et une couleur. Les libellés, montants et états restent lisibles indépendamment des couleurs.

## Typographie et marque

Montserrat est embarquée avec ses graisses variables ; Regular sert aux textes et Bold aux titres et au lettrage. Les autres graisses disponibles structurent les états et les compteurs. La licence SIL OFL est conservée dans `licenses/Montserrat-OFL.txt`.

Le nom affiché est **RIVÉO**, avec son accent. `RiveoWordmark` affiche les contours Android reconstitués en Montserrat Bold. Il pourra être remplacé par le logo vectoriel original lorsqu’il sera fourni. Le nom des packages et les identifiants Android restent `fr.ecolocal.riveo` pour conserver l’installation et les données locales.

Les courbes bleu, orange, turquoise et jaune évoquent les deux rives sur les panneaux nuit. Les actions et informations utilisent des icônes tracées, avec les formes arrondies de la nouvelle planche.

## Aperçu du bus

`BusPreviewActivity` conserve le prototype de jauge dans un écran debug distinct. La carrosserie est bleue, la progression turquoise, le palier atteint jaune et le repère orange. Le compteur affiche les passages dans la zone ; il ne décrit pas l’occupation du véhicule. Les seuils de l’aperçu restent illustratifs.

La version compacte figure dans « À découvrir autour de vous » et dans Explorer. La fiche affiche les quatre seuils et le nombre de passages dans la zone.

## Vérification initiale du 17 décembre 2026 avant intégration

- Compilation debug, compilation des tests et analyse Android réussies.
- Sept tests unitaires et quatre tests instrumentés réussis sur Pixel 9.
- Carte, portefeuille et aperçu du bus inspectés visuellement sur le téléphone.
- Journal existant conservé après installation et tests ; solde de démonstration vérifié à 500 points.
- Les captures locales sont dans `ref/da-carte.png`, `ref/da-points.png` et `ref/da-bus.png`, ignorées par Git.

Le fichier local `ref/RIVEO.jpg` est l’ancienne planche graphique ; la palette et les composants de thème actuels suivent la nouvelle planche transmise dans la conversation.

## Vérification après intégration

Les dix tests unitaires couvrent notamment les seuils inclusifs, la recherche et le classement des sorties. Les six tests instrumentés sur Pixel 9 couvrent la persistance, le parcours de validation, les favoris et le passage de la liste à la carte avec un filtre. Le journal de démonstration a été comparé avant et après installation. Il est resté identique, avec 500 points. Les lectures physiques QR et NFC ont été vérifiées lors du POC initial.
