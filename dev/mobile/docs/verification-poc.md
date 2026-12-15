# Vérification du POC Riveo — 15 décembre 2026

## Résultat

APK debug compilé et installé sur le Pixel 9. Parcours réel NFC puis QR terminé sur l’appareil : les deux lectures ont été enregistrées et 100 points × 3 ont produit un crédit unique de 300 points. Le solde de 300 points est toujours présent après arrêt forcé et redémarrage de l’application.

## Contrôles effectués

| Contrôle | Résultat |
|---|---|
| `assembleDebug` | Réussi |
| `testDebugUnitTest` | 7 tests réussis, aucune erreur |
| `lintDebug` | Réussi, aucune erreur bloquante ; avertissements de dépendances/conventions Android |
| Tests instrumentés sur Pixel 9 | 4 tests réussis |
| Fond cartographique OSM | Affiché sur le Pixel, attribution visible |
| Filtres et affichage des événements | Présents et vérifiés sur l’écran final |
| Navigation carte → points → fiche → passage | Test instrumenté réussi |
| NFC réel | Tag/carte présenté par l’utilisateur, validation enregistrée |
| QR réel | QR de démonstration reconnu par la caméra, validation enregistrée |
| Crédit combiné | 300 points après les deux lectures ; aucun crédit avant le QR |
| Redémarrage de l’application | Solde de 300 points conservé |
| Non-duplication, ordre des lectures et séparation des passages | Tests unitaires et tests du repository sur appareil réussis |
| Rechargement et réinitialisation du journal | Tests instrumentés réussis dans un stockage distinct de la démo |

Le test de navigation utilise Espresso 3.7.0 explicitement, pour éviter l’incompatibilité de l’ancienne dépendance transitive avec le système du Pixel.

Les tests instrumentés utilisent trois tests de persistance et un test de navigation. Les tests de persistance n’écrivent pas dans le journal utilisateur de démonstration. Le package de test a été retiré du téléphone après les essais ; l’application Riveo reste installée.

## Limites de ce qui a été vérifié

Les événements, horaires, disponibilités de vélos, affluences et multiplicateurs sont fictifs. Le backend métier n’est pas utilisé. Le QR et le NFC déclenchent uniquement les validations du scénario POC, sans contrôle d’authenticité ou de trajet.

L’affichage de l’état hors connexion est implémenté, mais aucune coupure réseau forcée du téléphone n’a été effectuée. La branche de refus de permission caméra et le cas d’un téléphone sans NFC restent à vérifier manuellement sur des configurations adaptées.

Les bons d’achat et les comptes utilisateurs sont hors du périmètre réalisé. La police Inter est embarquée ; le fichier Articulat CF et un logo vectoriel restent à fournir pour reproduire exactement toute la charte.

L’APK est disponible dans `app/build/outputs/apk/debug/app-debug.apk`. Les fichiers `ref/`, `local.properties`, caches et sorties de build restent ignorés par Git.
