-- Source: branch penaclaire, sql/velo_02_vues.sql (pipeline by pénaclaire), copied unchanged.
-- pipeline_velo (base « velo », séparée de « metropole ») — vues d'analyse (rejouables)

-- Offre vélo autour de chaque événement
CREATE OR REPLACE VIEW v_event_offre_velo AS
WITH lov AS (
    SELECT el.event_uid, COUNT(*) AS nb, COALESCE(SUM(s.capacity), 0) AS cap, MIN(el.distance_m) AS dmin
    FROM event_lovelo el JOIN lovelo_stations s USING (station_id)
    GROUP BY el.event_uid
), park AS (
    SELECT ep.event_uid, COUNT(*) AS nb, COALESCE(SUM(p.capacity), 0) AS places
    FROM event_parkings ep JOIN bike_parkings p USING (parking_id)
    GROUP BY ep.event_uid
)
SELECT e.event_uid, e.title, e.city,
       COALESCE(lov.nb, 0)      AS nb_stations_lovelo,
       COALESCE(lov.cap, 0)     AS capacite_lovelo,
       lov.dmin::int            AS dist_station_proche_m,
       COALESCE(park.nb, 0)     AS nb_parkings,
       COALESCE(park.places, 0) AS places_parking
FROM events e
LEFT JOIN lov  ON lov.event_uid  = e.event_uid
LEFT JOIN park ON park.event_uid = e.event_uid;

-- Taux de remplissage moyen des stations proches PENDANT chaque occurrence d'événement,
-- comparé au même créneau horaire les autres jours (référence).
-- Un écart positif = plus de vélos déposés que d'habitude près de l'événement.
CREATE OR REPLACE VIEW v_event_occupation_lovelo AS
WITH pendant AS (
    SELECT o.event_uid, o.begin_ts, o.end_ts,
           AVG(st.bikes_available::float / NULLIF(s.capacity, 0)) AS taux_pendant,
           COUNT(*)                                                AS nb_releves_pendant
    FROM event_occurrences o
    JOIN event_lovelo el    ON el.event_uid = o.event_uid
    JOIN lovelo_stations s  ON s.station_id = el.station_id
    JOIN lovelo_status st   ON st.station_id = el.station_id
                           AND st.reported_at BETWEEN o.begin_ts AND o.end_ts
    GROUP BY o.event_uid, o.begin_ts, o.end_ts
),
reference AS (
    SELECT o.event_uid, o.begin_ts,
           AVG(st.bikes_available::float / NULLIF(s.capacity, 0)) AS taux_reference,
           COUNT(*)                                                AS nb_releves_reference
    FROM event_occurrences o
    JOIN event_lovelo el    ON el.event_uid = o.event_uid
    JOIN lovelo_stations s  ON s.station_id = el.station_id
    JOIN lovelo_status st   ON st.station_id = el.station_id
                           AND st.reported_at::date <> o.begin_ts::date
                           AND st.reported_at::time BETWEEN o.begin_ts::time AND o.end_ts::time
    WHERE o.end_ts::date = o.begin_ts::date          -- créneaux sur une seule journée
    GROUP BY o.event_uid, o.begin_ts
)
SELECT e.title, e.city, p.begin_ts, p.end_ts,
       ROUND(p.taux_pendant::numeric, 3)                       AS taux_pendant,
       ROUND(r.taux_reference::numeric, 3)                     AS taux_reference,
       ROUND((p.taux_pendant - r.taux_reference)::numeric, 3)  AS ecart,
       p.nb_releves_pendant, r.nb_releves_reference
FROM pendant p
JOIN events e USING (event_uid)
LEFT JOIN reference r ON r.event_uid = p.event_uid AND r.begin_ts = p.begin_ts;

-- Qualité : rejets par source et motif
CREATE OR REPLACE VIEW v_rejets AS
SELECT source, reason, COUNT(*) AS nb, MAX(rejected_at) AS dernier
FROM rejects GROUP BY source, reason ORDER BY source, nb DESC;

-- Dernier état connu de chaque station
CREATE OR REPLACE VIEW v_lovelo_dernier_etat AS
SELECT DISTINCT ON (s.station_id)
       s.station_id, s.name, s.capacity, st.bikes_available, st.docks_available,
       st.is_renting, st.reported_at
FROM lovelo_stations s
LEFT JOIN lovelo_status st USING (station_id)
ORDER BY s.station_id, st.reported_at DESC NULLS LAST;
