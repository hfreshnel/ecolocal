-- Source: branch penaclaire, sql/velo_01_schema.sql (pipeline by pénaclaire), copied unchanged.
-- pipeline_velo (base « velo », séparée de « metropole ») — schéma PostgreSQL
-- Lovélo (GBFS) + stationnements cyclables + événements OpenAgenda, reliés par la distance.
-- Le script est rejouable : il ne supprime aucune donnée (CREATE ... IF NOT EXISTS).

-- Distance en mètres entre deux points (haversine), sans PostGIS
CREATE OR REPLACE FUNCTION distance_m(lat1 float8, lon1 float8, lat2 float8, lon2 float8)
RETURNS float8 LANGUAGE sql IMMUTABLE AS $$
  SELECT 2 * 6371000 * asin(sqrt(
           power(sin(radians(lat2 - lat1) / 2), 2)
         + cos(radians(lat1)) * cos(radians(lat2)) * power(sin(radians(lon2 - lon1) / 2), 2)))
$$;

-- ------------------------------------------------------------------ Lovélo
CREATE TABLE IF NOT EXISTS lovelo_stations (
    station_id   TEXT PRIMARY KEY,
    name         TEXT NOT NULL,
    address      TEXT,
    lat          DOUBLE PRECISION NOT NULL,
    lon          DOUBLE PRECISION NOT NULL,
    capacity     INTEGER CHECK (capacity >= 0),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Un relevé par station et par horodatage de la source : la clé évite les doublons
-- quand on collecte plus souvent que la station ne se met à jour.
CREATE TABLE IF NOT EXISTS lovelo_status (
    station_id       TEXT NOT NULL REFERENCES lovelo_stations(station_id),
    reported_at      TIMESTAMPTZ NOT NULL,
    bikes_available  INTEGER NOT NULL CHECK (bikes_available >= 0),
    ebikes_available INTEGER CHECK (ebikes_available >= 0),
    docks_available  INTEGER CHECK (docks_available >= 0),
    is_renting       BOOLEAN,
    is_returning     BOOLEAN,
    collected_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (station_id, reported_at)
);
CREATE INDEX IF NOT EXISTS idx_lovelo_status_time ON lovelo_status (reported_at);

-- ------------------------------------------------- Stationnements cyclables
CREATE TABLE IF NOT EXISTS bike_parkings (
    parking_id     TEXT PRIMARY KEY,
    city_insee     TEXT,
    lat            DOUBLE PRECISION NOT NULL,
    lon            DOUBLE PRECISION NOT NULL,
    capacity       INTEGER CHECK (capacity >= 0),
    capacity_cargo INTEGER CHECK (capacity_cargo >= 0),
    furniture      TEXT,
    access         TEXT,
    is_free        BOOLEAN,
    is_covered     BOOLEAN,
    is_secured     BOOLEAN,
    updated_on     DATE,
    loaded_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- -------------------------------------------------------------- Événements
CREATE TABLE IF NOT EXISTS events (
    event_uid    BIGINT PRIMARY KEY,
    title        TEXT NOT NULL,
    keywords     TEXT[],
    venue_name   TEXT,
    address      TEXT,
    city         TEXT,
    lat          DOUBLE PRECISION,
    lon          DOUBLE PRECISION,
    status       INTEGER,            -- 1 programmé, 2 reporté, 3 en ligne, 4 complet, 5 annulé, 6 déplacé
    url          TEXT,
    updated_at   TIMESTAMPTZ,
    loaded_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS event_occurrences (
    event_uid  BIGINT NOT NULL REFERENCES events(event_uid) ON DELETE CASCADE,
    begin_ts   TIMESTAMPTZ NOT NULL,
    end_ts     TIMESTAMPTZ NOT NULL CHECK (end_ts >= begin_ts),
    PRIMARY KEY (event_uid, begin_ts)
);
CREATE INDEX IF NOT EXISTS idx_occ_time ON event_occurrences (begin_ts, end_ts);

-- ------------------------------------------------------ Liens (calculés)
CREATE TABLE IF NOT EXISTS event_lovelo (
    event_uid   BIGINT NOT NULL REFERENCES events(event_uid) ON DELETE CASCADE,
    station_id  TEXT   NOT NULL REFERENCES lovelo_stations(station_id),
    distance_m  DOUBLE PRECISION NOT NULL,
    PRIMARY KEY (event_uid, station_id)
);

CREATE TABLE IF NOT EXISTS event_parkings (
    event_uid   BIGINT NOT NULL REFERENCES events(event_uid) ON DELETE CASCADE,
    parking_id  TEXT   NOT NULL REFERENCES bike_parkings(parking_id),
    distance_m  DOUBLE PRECISION NOT NULL,
    PRIMARY KEY (event_uid, parking_id)
);

-- ------------------------------------------------------ Qualité et suivi
CREATE TABLE IF NOT EXISTS rejects (
    id           BIGSERIAL PRIMARY KEY,
    source       TEXT NOT NULL,       -- lovelo_stations | lovelo_status | bike_parkings | events
    record_id    TEXT,
    reason       TEXT NOT NULL,
    payload      JSONB,
    rejected_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS pipeline_runs (
    run_id        BIGSERIAL PRIMARY KEY,
    step          TEXT NOT NULL,
    started_at    TIMESTAMPTZ NOT NULL,
    ended_at      TIMESTAMPTZ,
    rows_in       INTEGER,
    rows_loaded   INTEGER,
    rows_rejected INTEGER,
    status        TEXT NOT NULL,      -- ok | erreur
    message       TEXT
);
