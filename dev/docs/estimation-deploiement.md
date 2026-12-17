# Estimation de déploiement de RIVÉO

Estimation de cadrage du 17 décembre 2026. Les fourchettes sont des hypothèses de budget et de charge, sans devis fournisseur ni mesure de charge de l’application. Les tarifs publics servent de repères. Aucun service n’a été souscrit.

## Hypothèses

- Application Android avec backend, PostgreSQL, collecte périodique des événements et indicateurs de mobilité, points et bons partenaires.
- Hébergement en France ou dans l’Union européenne pour le backend et les données applicatives.
- Les volumes sont des utilisateurs actifs mensuels, avec environ quatre consultations de carte par utilisateur et par mois. Le dimensionnement doit aussi tenir compte des connexions simultanées lors des événements.
- Compte par courriel, sans authentification payante par SMS, sans suivi GPS permanent et sans guidage routier intégré.
- Budgets exprimés en euros HT, hors financement des bons et intégration contractuelle au réseau de transport. Les prix fournisseurs en dollars sont conservés en dollars. Les enveloppes en euros ne constituent pas une conversion au cours du jour.

Le POC actuel utilise des données locales et accepte des QR et tags NFC quelconques. Sa démonstration ne nécessite aucun serveur métier supplémentaire. Le passage à un service réel comprend le travail restant sur les comptes, les données, la validation côté serveur, les points et les bons.

## Dépenses récurrentes

| Dimensionnement envisagé | Services techniques par mois | Maintenance par mois | Ensemble par mois |
|---|---:|---:|---:|
| Pilote, 1 000 actifs | 100–300 € | 300–1 200 € | 400–1 500 € |
| Déploiement local, 10 000 actifs | 400–1 500 € | 1 800–3 600 € | 2 200–5 100 € |
| Déploiement métropolitain, 50 000 actifs | 1 500–5 000 € | 3 600–9 000 € | 5 100–14 000 € |

Les services techniques comprennent API, collecte, base de données, stockage, sauvegardes, cartographie, courriels et supervision. La redondance augmente avec le niveau de déploiement. Ces enveloppes ne garantissent pas une capacité ni un niveau de disponibilité.

La maintenance est valorisée avec une hypothèse de 600 € HT par jour, pour respectivement 0,5–2, 3–6 et 6–15 jours par mois. Elle couvre surveillance, mises à jour, incidents ordinaires et corrections. Une astreinte permanente, les évolutions fonctionnelles importantes, l’assistance aux citoyens et l’animation des partenaires demanderaient un budget complémentaire. Si le travail est internalisé, il reste une charge de personnel.

### Exemple de répartition du budget technique du pilote

| Poste | Budget mensuel |
|---|---:|
| API et collecte | 20–50 € |
| PostgreSQL | 20–50 € |
| Stockage, disques et sauvegardes | 5–15 € |
| Fournisseur cartographique | 30–80 € |
| Courriels, journaux et supervision | 10–40 € |
| Nom de domaine, coût annuel réparti | 1–3 € |
| Sous-total | 86–238 € |

Avec environ 20 % de réserve, retenir une enveloppe arrondie de 100–300 € par mois.

## Repères fournisseurs vérifiés

- [Scaleway Instances](https://www.scaleway.com/en/pricing/virtual-instances/) affiche environ 14,74 €/mois pour DEV1-M et 31,27 €/mois pour DEV1-L, hors taxes. Les disques et options réseau doivent être ajoutés selon la configuration.
- [Scaleway PostgreSQL](https://www.scaleway.com/en/pricing/managed-databases/) affiche DB-PLAY2-NANO à 0,0432 €/heure, soit 31,54 € pour 730 heures, hors stockage et options de disponibilité.
- [MapTiler Flex](https://www.maptiler.com/cloud/pricing/) démarre à 30 $/mois, avec 500 000 requêtes API et des dépassements à 0,15 $ par millier. Avec une bibliothèque tierce, le trafic de tuiles est compté en requêtes. Une tuile raster de 256 pixels compte pour une requête, une tuile rendue de 512 pixels pour quatre.
- La [politique des tuiles publiques OpenStreetMap](https://operations.osmfoundation.org/policies/tiles/) précise que leur disponibilité fonctionne sans garantie de service. Le budget de production prévoit donc un fournisseur de tuiles ou un hébergement adapté.
- [Google Play](https://support.google.com/googleplay/android-developer/answer/6112435?hl=en) demande 25 $ de frais d’inscription uniques. Pour une future version iOS, le [programme Apple Developer](https://developer.apple.com/programs/whats-included/) affiche 99 $ par an, avant éventuelle exonération et selon les conditions locales. Le développement iOS n’est pas inclus dans cette estimation.

À titre de sensibilité, avec quatre consultations et 50 requêtes cartographiques facturables par consultation, 1 000 actifs produisent 200 000 requêtes, 10 000 en produisent 2 millions et 50 000 en produisent 10 millions. Selon le barème Flex, cela représente respectivement 30 $, 255 $ et 1 455 $ par mois. Le nombre de requêtes par consultation est une hypothèse à mesurer. Le cache, les zooms et le format des tuiles peuvent le modifier fortement.

## Travail initial

Hypothèse de valorisation du travail, sans prétention de tarif moyen du marché, 600 € HT par jour.

| Lot | Charge estimée | Coût estimé |
|---|---:|---:|
| Déploiement technique d’une application et d’un backend déjà prêts, automatisation, sauvegardes, alertes et recette | 5–10 jours | 3 000–6 000 € |
| Complément pour passer du POC à un pilote Android réel, comptes, branchement des flux, règles serveur, validation, bons simples et interface d’administration minimale | 30–60 jours | 18 000–36 000 € |
| Total indicatif en partant du POC | 35–70 jours | 21 000–42 000 € |

Le second lot dépend du travail effectivement livré par les équipes backend et données. Il ne faut pas le facturer une seconde fois s’il est déjà réalisé. Cette estimation n’inclut pas le développement d’une version iOS, les exigences institutionnelles encore inconnues, une expertise de sécurité indépendante ni les travaux spécifiques nécessaires au partenariat transport.

## Financement des bons et partenariat transport

Le coût des bons dépend des conversions effectives, de la valeur du bon et de la part prise en charge par les commerçants ou la collectivité. Aucune conversion point/euro n’a été décidée.

Exemple purement budgétaire, 1 000 actifs × 20 % convertissant un bon de 5 € chaque mois = 1 000 € de valeur de bons mensuelle. Si la collectivité en finance la totalité, ajouter 12 000 € par an. Des points crédités ne constituent pas immédiatement une dépense de trésorerie, mais leur conversion future doit être budgétée.

Le prix d’accès aux validations, la convention de partenariat et l’intégration transport ne sont pas connus. Ils restent à chiffrer avec le réseau. Aucun prix nul n’est présumé.

## Scénario de budget à présenter

Pour un pilote Android de 1 000 actifs, retenir 200 €/mois de services techniques et une journée de maintenance valorisée à 600 €/mois, soit 9 600 €/an. Avec l’exemple de 1 000 €/mois de bons financés, l’exploitation atteint 21 600 €/an.

En ajoutant 21 000–42 000 € de préparation initiale à partir du POC, la première année représente environ 43 000–64 000 € HT, sous les hypothèses indiquées, hors partenariat transport, communication et animation des commerçants. Une marge projet supplémentaire peut être prévue lorsque ces postes seront connus.
