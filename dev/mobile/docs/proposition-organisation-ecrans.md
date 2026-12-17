# Organisation des écrans RIVÉO

Intégration du 17 décembre 2026 dans le POC Android.

## Navigation

Quatre entrées principales : **Accueil · Explorer · Mes sorties · Mes points**.

Le profil de démonstration et les informations générales sont accessibles depuis l’icône de profil. Les favoris sont regroupés dans « Mes sorties ». Le parcours QR/NFC reste accessible depuis une fiche de zone ou d’événement.

## Écrans et correspondances

| Écran | Éléments repris de la planche | Fonctionnement repris du POC |
|---|---|---|
| Accueil | Logo, accroche, grand visuel du territoire, recherche et catégories, cartes illustrées | Mise en avant du nom, de la date, de l’heure et de l’affluence ; raccourci direct vers la carte ; solde disponible dans l’en-tête |
| Explorer | Catalogue d’événements et filtres | Carte OSM actuelle avec événements, arrêts bus/métro et stations Lovélo ; bascule Liste / Carte conservant les filtres |
| Détail événement / zone | Photo, titre, date et heure, adresse, catégories, favori et bouton orange | Transports proches, affluence locale, nombre de passages, bus gradué et multiplicateur ; bouton « Valider mon passage » |
| Mes sorties | Liste illustrée avec À venir / Passées | Événements enregistrés et historique de passages ; badge explicite « Passage validé » si les deux lectures ont été effectuées |
| Mes points | Panneaux et motifs de la nouvelle DA | Solde, historique des crédits et état des futurs avantages partenaires |
| Validation du passage | Habillage de la nouvelle DA | Écran actuel QR + NFC dans les deux ordres, progression, confirmation et attribution unique des points |

## Parcours principal

1. L’utilisateur découvre un lieu ou événement depuis Accueil ou Explorer.
2. Il ouvre la fiche : nom, date, heure et lieu restent prioritaires.
3. Il consulte les transports disponibles et l’affluence de la zone.
4. Il lance « Valider mon passage » : QR et NFC alimentent la session existante.
5. Il retrouve le passage dans Mes sorties et le crédit dans Mes points.

Le bouton orange de la maquette devient « Valider mon passage », cohérent avec le fonctionnement du POC. La réservation et la vente de billets n’entrent pas dans cette proposition.

La lecture QR conserve son rôle de confirmation de présence dans la zone. L’historique « Passées » ne constitue pas une preuve de participation à l’événement. Les personnes comptées par les indicateurs d’affluence ne sont pas rattachées individuellement aux événements.

## Cartes et jauge du bus

Les cartes présentent la date, l’heure, le lieu et un bus compact. La fiche montre les seuils et le multiplicateur atteint. Les données de démonstration sont décrites dans le [guide du mobile](../README.md).

Les sorties enregistrées sont classées selon leur heure de fin. Un favori et un passage correspondant au même identifiant occupent une seule ligne. Retirer le favori conserve le passage et son crédit. Réinitialiser la démonstration supprime aussi les favoris.
