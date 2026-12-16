import pandas as pd

from transform import clean_velo as clean


def test_stations_rejette_doublon_et_hors_metropole():
    raw = [
        {"station_id": "1", "name": " Gare  Rive Droite ", "lat": 49.449, "lon": 1.094, "capacity": 20},
        {"station_id": "1", "name": "Doublon", "lat": 49.449, "lon": 1.094},
        {"station_id": "2", "name": "Paris", "lat": 48.85, "lon": 2.35},
        {"name": "Sans id", "lat": 49.44, "lon": 1.09},
    ]
    ok, rej = clean.clean_stations(raw)
    assert [s["station_id"] for s in ok] == ["1"]
    assert ok[0]["name"] == "Gare Rive Droite"
    assert {r["reason"] for r in rej} == {"doublon", "coordonnees hors Metropole", "identifiant manquant"}


def test_status_controles():
    known = {"1", "2"}
    raw = [
        {"station_id": "1", "last_reported": 1765800000, "num_bikes_available": 4, "num_docks_available": 6,
         "is_renting": 1, "is_returning": True,
         "vehicle_types_available": [{"vehicle_type_id": "e", "count": 3}, {"vehicle_type_id": "m", "count": 1}]},
        {"station_id": "2", "last_reported": 1765800000, "num_bikes_available": -1},
        {"station_id": "9", "last_reported": 1765800000, "num_bikes_available": 1},
        {"station_id": "1", "last_reported": "abc", "num_bikes_available": 1},
    ]
    vt = [{"vehicle_type_id": "e", "propulsion_type": "electric_assist"}, {"vehicle_type_id": "m", "propulsion_type": "human"}]
    ok, rej = clean.clean_status(raw, known, vt, {"1": 10})
    assert len(ok) == 1 and ok[0]["ebikes_available"] == 3 and ok[0]["is_renting"] is True
    assert {r["reason"] for r in rej} == {"compteur negatif ou manquant", "station inconnue", "horodatage invalide"}


def test_parkings_coordonnees_et_booleens():
    df = pd.DataFrame({
        "id_local": ["A", "B", "C"],
        "coordonneesxy": ["[1.0930, 49.4420]", "49.44, 1.09", "[2.35, 48.85]"],
        "capacite": ["10", "6", "4"],
        "gratuit": ["true", "Oui", None],
        "Couverture": ["false", "non", None],
        "date_maj": ["2025-03-01", "", None],
    })
    ok, rej = clean.clean_parkings(df)
    assert [p["parking_id"] for p in ok] == ["A", "B"]
    assert abs(ok[1]["lat"] - 49.44) < 1e-9 and abs(ok[1]["lon"] - 1.09) < 1e-9   # ordre inversé corrigé
    assert ok[0]["is_free"] is True and ok[1]["is_covered"] is False
    assert rej[0]["reason"] == "coordonnees hors Metropole"


def test_events_occurrences_et_rejets():
    raw = [
        {"uid": 10, "slug": "concert", "title": "Concert", "keywords": ["Musique ", ""], "status": 1,
         "location": {"name": "106", "city": "Rouen", "latitude": 49.43, "longitude": 1.07},
         "timings": [{"begin": "2026-12-20T19:00:00+01:00", "end": "2026-12-20T22:00:00+01:00"},
                     {"begin": "2026-12-20T19:00:00+01:00", "end": "2026-12-20T22:00:00+01:00"},
                     {"begin": "2026-12-21T19:00:00+01:00", "end": "2026-12-21T18:00:00+01:00"}]},
        {"uid": 11, "title": "Sans lieu", "location": {}, "timings": []},
        {"uid": 12, "title": "Sans date", "location": {"latitude": 49.43, "longitude": 1.07}, "timings": []},
    ]
    events, occs, rej = clean.clean_events(raw)
    assert [e["event_uid"] for e in events] == [10]
    assert events[0]["keywords"] == ["musique"]
    assert len(occs) == 1                      # doublon et créneau incohérent retirés
    assert {r["reason"] for r in rej} == {"lieu hors Metropole ou non geolocalise", "aucune date valide"}
