# Rapport de test du backend Riveo — 16 décembre 2026

Critères : [TEST-CRITERIA.md](TEST-CRITERIA.md), écrits avant les tests. Base : PostgreSQL 17 sur Neon
(projet `ecolocal-staging`, branche `tests` pour la suite automatique, branche `main` pour l'essai manuel).
Commande : `python -m pytest -v` → **36 tests réussis, 0 échec** (37 s).

## Résultat critère par critère

| # | Critère | Résultat | Preuve |
|---|---|---|---|
| A1 | `/health` sans base | ✅ réussi | `test_a1` : la connexion est remplacée par une erreur, `/health` répond 200 |
| A2 | `/health/db` | ✅ réussi | `test_a2` |
| A3 | Migrations rejouables | ✅ réussi | `test_a3` : 4 appliquées, puis 0 ; même résultat sur staging et production |
| A4 | Rôle applicatif sans écriture sur le pipeline | ✅ réussi | `test_a4` : `InsufficientPrivilege` sur INSERT, DELETE, UPDATE |
| B1 | Liste des zones | ✅ réussi | `test_b1` |
| B2 | Fiche d'une zone | ✅ réussi | `test_b2` : événements du jour et du lendemain, arrêts ; un relevé daté du futur n'est pas montré |
| B3 | Événements d'une période | ✅ réussi | `test_b3` : annulé exclu, tri, zone rattachée, période inversée refusée |
| B4 | Arrêts filtrés | ✅ réussi | `test_b4` |
| C1 | QR tournant | ✅ réussi | `test_c1` |
| C2 | Badge signé | ✅ réussi | `test_c2` |
| C3 | Paliers | ✅ réussi | `test_c3`, `test_c3b` (petits nombres = bruit) |
| C4 | Rives | ✅ réussi | `test_c4` |
| C5 | Distance | ✅ réussi | `test_c5` |
| D1 | Zone très fréquentée → ×3 | ✅ réussi | `test_d1_d2_d3` |
| D2 | Zone habituelle → ×1 | ✅ réussi | idem, indice = 1,00 |
| D3 | Sans station, sans relevé récent, sans historique → inconnue ×1 | ✅ réussi | idem |
| E1 | Jeton obligatoire | ✅ réussi | `test_e1` |
| E2 | Parcours complet crédité | ✅ réussi | `test_e2` : ×3, 300 points, solde et historique |
| E3 | Présence avant transport refusée | ✅ réussi | `test_e3` |
| E4 | Badge rejoué refusé | ✅ réussi | `test_e4` (+ signature fausse) |
| E5 | QR expiré, autre zone, hors zone | ✅ réussi | `test_e5` |
| E6 | Présence > 60 min après transport | ✅ réussi | `test_e6` |
| E7 | Une fois par zone et par jour | ✅ réussi | `test_e7` |
| E8 | 3 passages par jour au plus | ✅ réussi | `test_e8` |
| E9 | Bonus autre rive | ✅ réussi | `test_e9` : ×4, 400 points |
| E10 | Palier figé à l'ouverture | ✅ réussi | `test_e10` : la zone retombe à ×1, le passage garde ×3 |
| E11 | Même zone ouverte deux fois | ✅ réussi | `test_e11` |
| E12 | Pas de double crédit | ✅ réussi | `test_e12` |
| F1 | Offres | ✅ réussi | `test_f1` |
| F2 | Échange de points | ✅ réussi | `test_f2_f3` |
| F3 | Points insuffisants | ✅ réussi | `test_f2_f3` |
| F4 | Échanges simultanés | ✅ réussi | `test_f4` : 4 requêtes en parallèle, 1 acceptée, 3 refusées, solde 100 |
| F5 | Encaissement | ✅ réussi | `test_f5` : autre commerce 404, fausse clé 401, second encaissement 409 |
| G1 | Volume généré | ✅ réussi | staging : 13 zones, 60 stations, 164 220 relevés, 323 événements (454 dates), 130 arrêts, 190 badges, 600 utilisateurs, 3 500 passages, 24 commerces, 48 offres, 432 bons, 260 stationnements ; aucun solde négatif |
| G2 | Paliers variés après génération | ✅ réussi | 2 zones ×3 (événements en cours), 10 ×1, 1 inconnue ; à +11 h, une autre zone passe ×3 |
| G3 | Administration protégée | ✅ réussi | `test_g3` |
| G4 | Aucun secret dans le dépôt | ✅ réussi | les 10 valeurs secrètes des fichiers `.secrets/kete/ecolocal*.env` cherchées avec `git grep` : 0 trouvée |
| G5 | Parcours réel par HTTP | ✅ réussi | voir ci-dessous |

Tests en plus des critères : expiration d'un passage, passage d'une autre personne invisible (404), expiration
d'un bon, cohérence du code affiché par l'écran.

**Les tests détectent bien les fautes** : en cassant volontairement deux règles (compteur du badge accepté s'il
est égal, zone du QR non vérifiée), `test_e4` et `test_e5` échouent ; le code a été remis en état ensuite.

## G5 — essai manuel, API lancée avec uvicorn sur la base staging

```text
200 GET /health
200 GET /health/db
paliers : jardin-des-plantes×3 quais-rive-droite×3 docks-76×1 … zenith×1 (sans station)
200 GET /events (48 h) → 23 occurrences
200 GET /stops?kind=lovelo près du centre → Quais rive droite A : 19 vélos, relevé 22:45 UTC
200/200 jardin-des-plantes : ×3 + autre rive = ×4 → 520 pts (présence avant transport : transport_required ; GPS à 2 km : out_of_zone)
200/200 quais-rive-droite : ×3 + autre rive = ×4 → 400 pts (idem)
200/200 docks-76 : ×1 + autre rive = ×2 → 240 pts (idem)
409 4e passage du jour → daily_limit_reached
solde 1160 · 3 lignes d'historique
201 bon « Bon de 3 € chez Épicerie vrac du Robec » (600 pts)
200 encaissement par le commerce
409 second encaissement → voucher_already_redeemed
solde final 560
401 admin sans clé
```

## Défauts trouvés et corrigés pendant les tests

| Défaut | Correction |
|---|---|
| Les rôles créés par l'API Neon appartiennent à `neon_superuser` : le rôle de l'API pouvait écrire dans les tables du pipeline | Rôle `riveo_api` créé en SQL, ancien rôle supprimé, test A4 |
| 7 zones sur 13 à ×3 sans événement : 4 vélos au lieu de 1,2 donnaient un indice de 1,9 | Règle « au moins 5 arrivées de plus que d'habitude » (D11), test C3b |
| Le dernier relevé d'une station pouvait être un relevé daté du futur | Relevé borné à l'heure courante, test B2 |
| Générateur : effet des événements trop large (600 m) et zones « en direct » voisines, d'où des zones voisines toutes à ×3 | Effet limité à 300 m, zones en direct éloignées de plus de 1,8 km |

## Limites, dites franchement

- Les preuves restent des **indices** : un badge prouve qu'on est passé à l'arrêt, pas qu'on a voyagé ; le GPS se
  falsifie. Seules les données de validation de l'exploitant et de l'opérateur Lovélo en feraient des preuves (D9).
- Le badge et l'écran de zone sont **simulés** par des routes d'administration.
- Le lien du compte Lovélo n'est **pas implémenté** (D8).
- Les données sont **générées** ; la base de production a le schéma mais aucune donnée.
- Le mobile n'est pas encore branché sur l'API (voir [API.md](API.md), section 5).
