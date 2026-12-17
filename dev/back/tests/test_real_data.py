"""Readers of the real data files (D29) and of the Astuce GTFS (D30). No database needed."""
import json

from app import real_data
from app.import_gtfs import read_stations


def _write(folder, name, text):
    (folder / name).write_text(text, encoding="utf-8")


def test_gtfs_groups_platforms_by_station(tmp_path):
    _write(tmp_path, "stops.txt", "stop_id,stop_name,stop_lat,stop_lon,location_type,parent_station\n"
           "S1,Théâtre des Arts,49.44,1.09,1,\nQ1,Théâtre des Arts,49.44,1.09,0,S1\nQ2,Théâtre des Arts,49.44,1.09,0,S1\n"
           "B1,Saint-Sever,49.43,1.08,0,\n")
    _write(tmp_path, "routes.txt", "route_id,route_short_name,route_long_name,route_type\nM,Métro,,0\nF1,F1,,3\n")
    _write(tmp_path, "trips.txt", "route_id,service_id,trip_id\nM,s,t1\nF1,s,t2\n")
    _write(tmp_path, "stop_times.txt", "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n"
           "t1,08:00:00,08:00:00,Q1,1\nt2,08:05:00,08:05:00,Q2,1\nt2,08:10:00,08:10:00,B1,2\n")
    rows = {r[0]: r for r in read_stations(str(tmp_path))}
    assert set(rows) == {"astuce-S1", "astuce-B1"}
    assert rows["astuce-S1"][2] == "metro" and rows["astuce-S1"][3] == ["F1", "Métro"]
    assert rows["astuce-B1"][2] == "bus"


def test_openagenda_skips_online_only_and_keeps_timings(tmp_path):
    ev = [{"uid": 1, "title": {"fr": "Concert"}, "attendanceMode": 1, "status": 6, "canonicalUrl": "u",
           "updatedAt": "2026-12-01T10:00:00.000Z", "location": {"name": "Salle", "city": "Rouen", "latitude": 49.4,
                                                                 "longitude": 1.09},
           "timings": [{"begin": "2026-12-17T20:00:00+01:00", "end": "2026-12-17T22:00:00+01:00"}]},
          {"uid": 2, "title": "Webinaire", "attendanceMode": 2, "location": {}, "timings": []}]
    _write(tmp_path, "openagenda_events_x.json", json.dumps(ev))
    out = real_data.load_events(str(tmp_path))
    assert [e["event_uid"] for e in out] == [1]
    assert out[0]["title"] == "Concert" and out[0]["status"] == 6 and len(out[0]["occurrences"]) == 1


def test_parkings_read_lon_lat_order(tmp_path):
    _write(tmp_path, "stationnements_cyclables_x.csv",
           "id_osm;coordonneesxy;capacite;capacite_cargo;type_accroche;mobilier;acces;gratuit;source;date_maj;commentaire;id_local;code_com\n"
           "1;[1.10,49.44];8;0;CADRE;ARCEAU;LIBRE ACCES;VRAI;MRN;2023-01-11; ;46;76540\n")
    row = real_data.load_parkings(str(tmp_path))[0]
    assert row[0] == "mrn-46" and row[2] == 49.44 and row[3] == 1.10 and row[4] == 8 and row[8] is True
