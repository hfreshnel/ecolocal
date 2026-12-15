# EcoLocal

Collecte et croisement de données ouvertes de la **Métropole Rouen Normandie** :

| Source | Contenu | Script |
|---|---|---|
| OpenAgenda – agenda `rouen-normandie-metropole` | Événements (titre, dates, lieu, commune, coordonnées, mots-clés) | `src/collect_openagenda.py` |
| transport.data.gouv.fr – « Réseau urbain Astuce » (GTFS) | Lignes métro / TEOR / bus / bac, arrêts, horaires | `src/collect_transport.py` |
| bus-tracker.fr – GTFS-RT Transdev Rouen (JSON) | Positions temps réel des véhicules (instantané) | `src/collect_transport.py --temps-reel` |
| Croisement | Arrêt le plus proche de chaque événement, lignes, fréquence de desserte, accessibilité TC | `src/build_dataset.py` |

## Arborescence

```
EcoLocal/
├── src/
│   ├── config.py              URLs, chemins, paramètres (lit .env)
│   ├── collect_openagenda.py  événements OpenAgenda
│   ├── collect_transport.py   GTFS Astuce + temps réel
│   ├── build_dataset.py       croisement événements × arrêts
│   └── run_all.py             chaîne complète
├── data/
│   ├── raw/                   fichiers bruts (JSON OpenAgenda, GTFS extrait, instantanés RT)
│   └── processed/             CSV propres
├── logs/                      journaux d'exécution
├── .env.example
├── requirements.txt
└── run_all.bat                double-clic sous Windows
```

## Installation (Anaconda Prompt ou terminal VS Code)

```bat
cd /d E:\EcoLocal
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

## Clé OpenAgenda

L'API OpenAgenda v2 demande une **clé publique de lecture** (gratuite) :
1. Crée un compte sur openagenda.com
2. Paramètres du compte → section **API** → copie la *clé publique*
3. Colle-la dans `.env` : `OPENAGENDA_KEY=ta_cle`

Sans clé, le script bascule automatiquement sur le jeu national
« evenements-publics-openagenda » (Opendatasoft), filtré à 25 km autour de Rouen
(`RAYON_KM` dans `.env`). Ce repli contient aussi des événements d'autres agendas.

## Lancer

```bat
python src\run_all.py                       :: tout
python src\collect_openagenda.py --passes   :: inclure les événements passés
python src\collect_transport.py --temps-reel
python src\build_dataset.py
```

## Sorties (`data/processed/`)

- `events.csv` — un événement par ligne
- `routes.csv` — lignes du réseau avec leur mode (Métro, Tram/TEOR, Bus, Ferry)
- `stops.csv` — arrêts + `passages_jour`, `passages_soir_19_24h`, `nb_lignes`, `lignes`, `modes`
  (calculés sur le prochain mardi, jour de semaine type)
- `stop_routes.csv` — table arrêt ↔ ligne
- `events_transport.csv` — événements enrichis : `arret_proche`, `dist_arret_m`, `lignes_arret`,
  `nb_arrets_500m`, `passages_jour_500m`, `passages_soir_500m`, `accessibilite_tc`

## Règle d'accessibilité TC (à ajuster)

| Niveau | Condition |
|---|---|
| très bonne | arrêt ≤ 300 m et ≥ 200 passages/jour dans un rayon de 500 m |
| bonne | arrêt ≤ 500 m et ≥ 50 passages/jour dans 500 m |
| moyenne | arrêt ≤ 800 m |
| faible | au-delà |

## Licences

- GTFS Astuce : Métropole Rouen Normandie, via transport.data.gouv.fr (Licence Ouverte / ODbL selon la ressource)
- OpenAgenda : chaque agenda précise sa licence (souvent Licence Ouverte) — à citer dans les rendus.

## Pistes

- Mesurer l'effet des événements sur la fréquentation (si données de validation disponibles)
- Carte (folium) des événements colorés par accessibilité TC
- Historiser les instantanés temps réel (tâche planifiée Windows) pour observer les retards les soirs d'événements
