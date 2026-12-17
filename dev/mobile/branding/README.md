# Lettrage RIVÉO préparé pour le mobile

Seule la planche graphique aplatie a été fournie. Les fichiers ci-dessous sont des **reconstitutions typographiques**, réalisées avec la police Montserrat à la graisse 700 indiquée dans la charte. Ils ne sont pas les originaux vectoriels de l’agence et ne garantissent pas la forme ou l’approche exacte du logo imprimé sur la planche.

| Fichier | Usage |
|---|---|
| `logos/riveo-nuit.svg` | Logo principal sur fond clair |
| `logos/riveo-craie.svg` | Version claire sur fond nuit ou photo sombre |
| `logos/riveo-bleu.svg` | Variante utilisant le bleu de marque |
| `../app/src/main/res/drawable/logo_riveo_*.xml` | Contours préparés au format VectorDrawable Android |

Les SVG ont un fond transparent et contiennent des contours : aucune police n’est nécessaire pour les afficher. Les trois variantes partagent exactement la même géométrie. Les fichiers Android sont directement utilisés par le mobile.

La variante bleue et la variante claire sont des déclinaisons préparées pour le produit ; la planche montre principalement le lettrage nuit. Aucun nouveau symbole de marque n’est inventé.

Pour régénérer les exports depuis `dev/mobile` :

```bash
python -m venv /tmp/riveo-brand-tools
/tmp/riveo-brand-tools/bin/pip install fonttools
/tmp/riveo-brand-tools/bin/python scripts/export_wordmark.py
```

La police source est `app/src/main/res/font/montserrat.ttf` ; sa licence SIL OFL est conservée dans `licenses/Montserrat-OFL.txt`. Les exports ont été préparés avec FontTools 4.69.1.

Les pictogrammes de calendrier, lieu, écologie, ticket, cœur et profil de la planche peuvent être couverts par la famille Material Outlined déjà utilisée par le mobile. Ils restent distincts du logo de marque.
