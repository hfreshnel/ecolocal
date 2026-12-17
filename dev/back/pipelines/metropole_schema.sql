-- Source: Axel, schema-only dump of the « metropole » database (fil rouge public + transport, realtime, simulation, analytics), 2026-12-17.
--
-- PostgreSQL database dump
--

\restrict tSjEXgCcvGfbuGh83wsbcBzmAOjPiBdB7HyHdDm6k4xW4o22emhdwfU8JoSj7y6

-- Dumped from database version 17.12 (Debian 17.12-1.pgdg13+1)
-- Dumped by pg_dump version 17.12 (Debian 17.12-1.pgdg13+1)

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: analytics; Type: SCHEMA; Schema: -; Owner: -
--

CREATE SCHEMA analytics;


--
-- Name: realtime; Type: SCHEMA; Schema: -; Owner: -
--

CREATE SCHEMA realtime;


--
-- Name: simulation; Type: SCHEMA; Schema: -; Owner: -
--

CREATE SCHEMA simulation;


--
-- Name: SCHEMA simulation; Type: COMMENT; Schema: -; Owner: -
--

COMMENT ON SCHEMA simulation IS 'RIVEO · Projection historique du GTFS et fréquentation synthétique du PoC.';


--
-- Name: transport; Type: SCHEMA; Schema: -; Owner: -
--

CREATE SCHEMA transport;


--
-- Name: SCHEMA transport; Type: COMMENT; Schema: -; Owner: -
--

COMMENT ON SCHEMA transport IS 'RIVEO · Référentiel Astuce et offre théorique publiée, sans mesure de voyageurs.';


--
-- Name: distance_m(double precision, double precision, double precision, double precision); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.distance_m(lat1 double precision, lon1 double precision, lat2 double precision, lon2 double precision) RETURNS double precision
    LANGUAGE sql IMMUTABLE
    AS $$
  SELECT 2 * 6371000 * asin(sqrt(
           power(sin(radians(lat2 - lat1) / 2), 2)
         + cos(radians(lat1)) * cos(radians(lat2)) * power(sin(radians(lon2 - lon1) / 2), 2)))
$$;


--
-- Name: register_calendar(jsonb); Type: FUNCTION; Schema: simulation; Owner: -
--

CREATE FUNCTION simulation.register_calendar(plan jsonb) RETURNS bigint
    LANGUAGE plpgsql
    AS $$
DECLARE
    bilan jsonb := plan->'report';
    version_source text := bilan->>'version_gtfs';
    periode daterange := daterange((bilan->>'debut')::date, (bilan->>'fin')::date, '[]');
    numero bigint;
    total_lignes bigint;
    total_modes jsonb;
BEGIN
    PERFORM pg_advisory_xact_lock(hashtext('riveo.simulation.calendar'));
    IF NOT EXISTS (SELECT FROM transport.feeds
                   WHERE gtfs_version = version_source AND source_sha256 = bilan->>'source_sha256')
       OR bilan->>'data_nature' IS DISTINCT FROM 'simulated_schedule'
       OR bilan->>'frequentation_generee' IS DISTINCT FROM 'false' THEN
        RAISE EXCEPTION 'Calendrier incompatible avec le GTFS chargé';
    END IF;
    SELECT simulation_id INTO numero FROM simulation.runs
    WHERE gtfs_version = version_source AND scenario = 'S0' AND period = periode
      AND generator_version = bilan->>'generator_version' AND parameters = bilan;
    IF numero IS NULL THEN
        INSERT INTO simulation.runs (gtfs_version, scenario, seed, generator_version, parameters, period)
        VALUES (version_source, 'S0', 0, bilan->>'generator_version', bilan, periode)
        RETURNING simulation_id INTO numero;

        INSERT INTO simulation.calendar_days
            (simulation_id, gtfs_version, period, service_date, source_service_date, method, is_holiday, is_school_break)
        SELECT numero, version_source, periode, j.*
        FROM jsonb_to_recordset(plan->'days') AS j(
            service_date date, source_service_date date, method text, is_holiday boolean, is_school_break boolean
        );
        INSERT INTO simulation.service_dates
            (simulation_id, gtfs_version, period, service_date, service_id, source_service_date)
        SELECT numero, version_source, periode, j.service_date, s.service_id, j.source_service_date
        FROM simulation.calendar_days j JOIN transport.service_dates s
          ON j.gtfs_version = s.gtfs_version AND j.source_service_date = s.service_date AND s.is_active
        WHERE j.simulation_id = numero;
    END IF;

    IF (SELECT count(*) FROM simulation.calendar_days WHERE simulation_id = numero)
            <> upper(periode) - lower(periode)
       OR (SELECT count(*) FROM simulation.service_dates WHERE simulation_id = numero)
            IS DISTINCT FROM (bilan->'volumes'->>'service_dates')::bigint
       OR EXISTS (
           SELECT service_date, source_service_date, method, is_holiday, is_school_break
           FROM simulation.calendar_days WHERE simulation_id = numero
           EXCEPT
           SELECT * FROM jsonb_to_recordset(plan->'days') AS j(
               service_date date, source_service_date date, method text, is_holiday boolean, is_school_break boolean
           )
       ) THEN
        RAISE EXCEPTION 'Calendrier journalier incomplet ou modifié';
    END IF;
    SELECT sum(n), coalesce(jsonb_object_agg(mode, courses), '{}'::jsonb)
    INTO total_lignes, total_modes
    FROM (
        SELECT mode, count(*) AS n, sum(projected_trips) AS courses
        FROM simulation.v_line_calendar WHERE simulation_id = numero GROUP BY mode
    ) m;
    IF coalesce(total_lignes, 0) IS DISTINCT FROM (bilan->'volumes'->>'line_calendar')::bigint
       OR total_modes IS DISTINCT FROM bilan->'courses_projetees' THEN
        RAISE EXCEPTION 'Offre projetée différente entre Python et PostgreSQL';
    END IF;
    RETURN numero;
END $$;


--
-- Name: service_instant(date, integer); Type: FUNCTION; Schema: transport; Owner: -
--

CREATE FUNCTION transport.service_instant(service_day date, seconds_from_origin integer) RETURNS timestamp with time zone
    LANGUAGE sql STABLE STRICT
    AS $$
    SELECT ((service_day + time '12:00') AT TIME ZONE 'Europe/Paris')
           - interval '12 hours' + seconds_from_origin * interval '1 second'
$$;


SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: astuce_impact_occurrences; Type: TABLE; Schema: analytics; Owner: -
--

CREATE TABLE analytics.astuce_impact_occurrences (
    run_id bigint NOT NULL,
    event_uid bigint NOT NULL,
    begin_ts timestamp with time zone NOT NULL,
    end_ts timestamp with time zone NOT NULL,
    report jsonb NOT NULL,
    CONSTRAINT astuce_impact_occurrences_check CHECK ((end_ts > begin_ts)),
    CONSTRAINT astuce_impact_occurrences_report_check CHECK ((((report ->> 'data_nature'::text) = 'synthetic_ridership'::text) AND ((report ->> 'statut'::text) = 'analyse_terminee'::text)))
);


--
-- Name: astuce_impact_runs; Type: TABLE; Schema: analytics; Owner: -
--

CREATE TABLE analytics.astuce_impact_runs (
    run_id bigint NOT NULL,
    dataset_id bigint NOT NULL,
    gtfs_version text NOT NULL,
    analysis_version text NOT NULL,
    result_sha256 text NOT NULL,
    selection_sha256 text NOT NULL,
    source_snapshot jsonb NOT NULL,
    selection jsonb NOT NULL,
    method jsonb NOT NULL,
    event_count integer NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT astuce_impact_runs_event_count_check CHECK (((event_count >= 1) AND (event_count <= 30))),
    CONSTRAINT astuce_impact_runs_result_sha256_check CHECK ((result_sha256 ~ '^[0-9a-f]{64}$'::text)),
    CONSTRAINT astuce_impact_runs_selection_check CHECK ((jsonb_typeof(selection) = 'array'::text)),
    CONSTRAINT astuce_impact_runs_selection_sha256_check CHECK ((selection_sha256 ~ '^[0-9a-f]{64}$'::text))
);


--
-- Name: astuce_impact_runs_run_id_seq; Type: SEQUENCE; Schema: analytics; Owner: -
--

ALTER TABLE analytics.astuce_impact_runs ALTER COLUMN run_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME analytics.astuce_impact_runs_run_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: v_astuce_event_impact; Type: VIEW; Schema: analytics; Owner: -
--

CREATE VIEW analytics.v_astuce_event_impact AS
 SELECT r.run_id,
    r.created_at,
    r.dataset_id,
    r.gtfs_version,
    r.analysis_version,
    o.event_uid,
    o.begin_ts,
    o.end_ts,
    ((o.report -> 'evenement'::text) ->> 'titre'::text) AS titre,
    ((o.report -> 'evenement'::text) ->> 'lieu'::text) AS lieu,
    ((o.report -> 'evenement'::text) ->> 'ville'::text) AS ville,
    ((o.report ->> 'rayon_m'::text))::integer AS rayon_m,
    ((o.report ->> 'arrets_zone'::text))::integer AS arrets_zone,
    ((o.report ->> 'stations_zone'::text))::integer AS stations_zone,
    ((((o.report -> 'fenetres'::text) -> 0) ->> 'autres_occurrences'::text))::integer AS autres_occurrences_observees,
    m.key AS mode_transport,
    ((m.value ->> 'passages_planifies_observes'::text))::bigint AS passages_planifies_observes,
    ((m.value ->> 'montees_simulees_observees'::text))::bigint AS montees_simulees_observees,
    ((m.value ->> 'semaines_reference_valides'::text))::integer AS semaines_reference_valides,
    ((m.value ->> 'passages_planifies_reference'::text))::numeric AS passages_planifies_reference,
    ((m.value ->> 'montees_simulees_reference'::text))::numeric AS montees_simulees_reference,
    ((m.value ->> 'indice_montees'::text))::numeric AS indice_montees,
    ((m.value ->> 'variation_pct'::text))::numeric AS variation_pct,
    ((m.value ->> 'indice_montees_par_passage'::text))::numeric AS indice_montees_par_passage,
    (m.value ->> 'statut'::text) AS statut_indice,
    (o.report ->> 'data_nature'::text) AS data_nature
   FROM ((analytics.astuce_impact_occurrences o
     JOIN analytics.astuce_impact_runs r USING (run_id))
     CROSS JOIN LATERAL jsonb_each((o.report -> 'indicateurs'::text)) m(key, value));


--
-- Name: VIEW v_astuce_event_impact; Type: COMMENT; Schema: analytics; Owner: -
--

COMMENT ON VIEW analytics.v_astuce_event_impact IS 'Indices de montées simulées par occurrence; ne constituent ni comptages réels ni preuve de causalité.';


--
-- Name: v_astuce_event_windows; Type: VIEW; Schema: analytics; Owner: -
--

CREATE VIEW analytics.v_astuce_event_windows AS
 SELECT r.run_id,
    r.dataset_id,
    r.gtfs_version,
    o.event_uid,
    o.begin_ts,
    ((w.value ->> 'semaine'::text))::integer AS semaine,
    ((w.value ->> 'debut'::text))::timestamp with time zone AS debut_fenetre,
    ((w.value ->> 'fin'::text))::timestamp with time zone AS fin_fenetre,
    ((w.value ->> 'autres_occurrences'::text))::integer AS autres_occurrences,
    (w.value ->> 'statut'::text) AS statut_fenetre,
    m.key AS mode_transport,
    ((m.value ->> 'passages_planifies'::text))::bigint AS passages_planifies,
    ((m.value ->> 'montees_simulees'::text))::bigint AS montees_simulees,
    (o.report ->> 'data_nature'::text) AS data_nature
   FROM (((analytics.astuce_impact_occurrences o
     JOIN analytics.astuce_impact_runs r USING (run_id))
     CROSS JOIN LATERAL jsonb_array_elements((o.report -> 'fenetres'::text)) w(value))
     CROSS JOIN LATERAL jsonb_each((w.value -> 'mesures'::text)) m(key, value));


--
-- Name: ridership_hourly; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.ridership_hourly (
    simulation_id bigint NOT NULL,
    gtfs_version text NOT NULL,
    service_date date NOT NULL,
    service_id text NOT NULL,
    route_id text NOT NULL,
    direction_id smallint NOT NULL,
    stop_id text NOT NULL,
    service_hour smallint NOT NULL,
    ts timestamp with time zone NOT NULL,
    boardings integer NOT NULL,
    alightings integer NOT NULL,
    is_synthetic boolean DEFAULT true NOT NULL,
    data_nature text DEFAULT 'synthetic'::text NOT NULL,
    CONSTRAINT ridership_hourly_alightings_check CHECK ((alightings >= 0)),
    CONSTRAINT ridership_hourly_boardings_check CHECK ((boardings >= 0)),
    CONSTRAINT ridership_hourly_check CHECK ((ts = transport.service_instant(service_date, (service_hour * 3600)))),
    CONSTRAINT ridership_hourly_data_nature_check CHECK ((data_nature = 'synthetic'::text)),
    CONSTRAINT ridership_hourly_is_synthetic_check CHECK (is_synthetic)
);


--
-- Name: routes; Type: TABLE; Schema: transport; Owner: -
--

CREATE TABLE transport.routes (
    gtfs_version text NOT NULL,
    route_id text NOT NULL,
    agency_id text NOT NULL,
    route_type smallint NOT NULL,
    mode text NOT NULL,
    route_family text NOT NULL,
    route_short_name text,
    route_short_name_raw text,
    route_long_name text,
    route_long_name_raw text,
    route_desc text,
    route_desc_raw text,
    route_url text,
    route_color text,
    route_text_color text,
    data_nature text NOT NULL,
    CONSTRAINT routes_check CHECK (((route_short_name IS NOT NULL) OR (route_long_name IS NOT NULL))),
    CONSTRAINT routes_check1 CHECK ((((route_type = 1) AND (mode = 'metro'::text)) OR ((route_type = 3) AND (mode = 'bus'::text)))),
    CONSTRAINT routes_data_nature_check CHECK ((data_nature = 'official_reference'::text)),
    CONSTRAINT routes_route_id_check CHECK ((btrim(route_id) <> ''::text))
);


--
-- Name: service_profiles; Type: TABLE; Schema: transport; Owner: -
--

CREATE TABLE transport.service_profiles (
    gtfs_version text NOT NULL,
    service_id text NOT NULL,
    route_id text NOT NULL,
    direction_id smallint NOT NULL,
    stop_id text NOT NULL,
    station_id text NOT NULL,
    service_hour smallint NOT NULL,
    day_offset smallint NOT NULL,
    clock_hour smallint NOT NULL,
    scheduled_calls integer NOT NULL,
    scheduled_trips integer NOT NULL,
    regular_pickups integer NOT NULL,
    regular_drop_offs integer NOT NULL,
    first_departure_seconds integer NOT NULL,
    last_departure_seconds integer NOT NULL,
    data_nature text NOT NULL,
    CONSTRAINT service_profiles_check CHECK ((day_offset = (service_hour / 24))),
    CONSTRAINT service_profiles_check1 CHECK ((clock_hour = ((service_hour)::integer % 24))),
    CONSTRAINT service_profiles_check2 CHECK (((scheduled_trips >= 1) AND (scheduled_trips <= scheduled_calls))),
    CONSTRAINT service_profiles_check3 CHECK (((regular_pickups >= 0) AND (regular_pickups <= scheduled_calls))),
    CONSTRAINT service_profiles_check4 CHECK (((regular_drop_offs >= 0) AND (regular_drop_offs <= scheduled_calls))),
    CONSTRAINT service_profiles_check5 CHECK ((last_departure_seconds >= first_departure_seconds)),
    CONSTRAINT service_profiles_check6 CHECK ((((first_departure_seconds / 3600) = service_hour) AND ((last_departure_seconds / 3600) = service_hour))),
    CONSTRAINT service_profiles_data_nature_check CHECK ((data_nature = 'scheduled'::text)),
    CONSTRAINT service_profiles_direction_id_check CHECK ((direction_id = ANY (ARRAY[0, 1]))),
    CONSTRAINT service_profiles_first_departure_seconds_check CHECK ((first_departure_seconds >= 0)),
    CONSTRAINT service_profiles_scheduled_calls_check CHECK ((scheduled_calls > 0)),
    CONSTRAINT service_profiles_service_hour_check CHECK (((service_hour >= 0) AND (service_hour <= 99)))
);


--
-- Name: v_ridership_hourly; Type: VIEW; Schema: analytics; Owner: -
--

CREATE VIEW analytics.v_ridership_hourly AS
 SELECT h.simulation_id,
    h.gtfs_version,
    r.mode,
    h.route_id,
    h.direction_id,
    p.station_id,
    h.stop_id,
    h.ts,
    sum(p.scheduled_calls) AS scheduled_calls,
    sum(p.scheduled_trips) AS scheduled_trips,
    sum(h.boardings) AS boardings,
    sum(h.alightings) AS alightings,
    h.is_synthetic,
    h.data_nature
   FROM ((simulation.ridership_hourly h
     JOIN transport.service_profiles p USING (gtfs_version, service_id, route_id, direction_id, stop_id, service_hour))
     JOIN transport.routes r USING (gtfs_version, route_id))
  GROUP BY h.simulation_id, h.gtfs_version, r.mode, h.route_id, h.direction_id, p.station_id, h.stop_id, h.ts, h.is_synthetic, h.data_nature;


--
-- Name: VIEW v_ridership_hourly; Type: COMMENT; Schema: analytics; Owner: -
--

COMMENT ON VIEW analytics.v_ridership_hourly IS 'Fréquentation synthétique par quai, ligne, sens, instant et simulation. Seuls les créneaux simulés figurent ici.';


--
-- Name: passage_templates; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.passage_templates (
    dataset_id bigint NOT NULL,
    template_id integer NOT NULL,
    gtfs_version text NOT NULL,
    trip_id text NOT NULL,
    stop_sequence integer NOT NULL,
    CONSTRAINT passage_templates_template_id_check CHECK (((template_id >= 0) AND (template_id <= 999999999)))
);


--
-- Name: ridership_datasets; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.ridership_datasets (
    dataset_id bigint NOT NULL,
    simulation_id bigint NOT NULL,
    gtfs_version text NOT NULL,
    period daterange NOT NULL,
    manifest_sha256 text NOT NULL,
    manifest jsonb NOT NULL,
    CONSTRAINT ridership_datasets_manifest_check CHECK (((manifest ->> 'data_nature'::text) = 'synthetic_ridership'::text))
);


--
-- Name: ridership_passages; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.ridership_passages (
    dataset_id bigint NOT NULL,
    service_date date NOT NULL,
    template_id integer NOT NULL,
    modele_id text NOT NULL,
    nb_montees smallint NOT NULL,
    CONSTRAINT ridership_passages_nb_montees_check CHECK (((nb_montees >= 0) AND (nb_montees <= 500)))
)
PARTITION BY RANGE (service_date);


--
-- Name: TABLE ridership_passages; Type: COMMENT; Schema: simulation; Owner: -
--

COMMENT ON TABLE simulation.ridership_passages IS 'Montées synthétiques; les 11 champs originaux sont restitués par analytics.v_ridership_passages. Ne pas confondre avec des comptages réels.';


--
-- Name: vehicle_models; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.vehicle_models (
    modele_id text NOT NULL,
    modele_vehicule text NOT NULL,
    mode_transport text NOT NULL,
    categorie text NOT NULL,
    capacite_vehicule integer NOT NULL,
    capacite_assise integer,
    capacite_debout integer,
    admissible_depuis date NOT NULL,
    nature_capacite text NOT NULL,
    url_source text,
    CONSTRAINT vehicle_models_capacite_assise_check CHECK ((capacite_assise >= 0)),
    CONSTRAINT vehicle_models_capacite_debout_check CHECK ((capacite_debout >= 0)),
    CONSTRAINT vehicle_models_capacite_vehicule_check CHECK (((capacite_vehicule >= 1) AND (capacite_vehicule <= 500))),
    CONSTRAINT vehicle_models_check CHECK (((capacite_assise IS NULL) = (capacite_debout IS NULL))),
    CONSTRAINT vehicle_models_check1 CHECK (((capacite_assise IS NULL) OR ((capacite_assise + capacite_debout) = capacite_vehicule))),
    CONSTRAINT vehicle_models_check2 CHECK (((nature_capacite = 'hypothese_poc'::text) OR ((url_source IS NOT NULL) AND (url_source ~~ 'https://%'::text)))),
    CONSTRAINT vehicle_models_mode_transport_check CHECK ((mode_transport = ANY (ARRAY['BUS'::text, 'METRO'::text]))),
    CONSTRAINT vehicle_models_modele_id_check CHECK ((btrim(modele_id) <> ''::text)),
    CONSTRAINT vehicle_models_nature_capacite_check CHECK ((nature_capacite = ANY (ARRAY['exemplaire_documente'::text, 'maximum_constructeur'::text, 'constructeur_rouen'::text, 'hypothese_poc'::text])))
);


--
-- Name: TABLE vehicle_models; Type: COMMENT; Schema: simulation; Owner: -
--

COMMENT ON TABLE simulation.vehicle_models IS 'Capacités de référence documentées ou hypothétiques du PoC; ne constitue pas un inventaire historique du parc.';


--
-- Name: stop_times; Type: TABLE; Schema: transport; Owner: -
--

CREATE TABLE transport.stop_times (
    gtfs_version text NOT NULL,
    trip_id text NOT NULL,
    stop_sequence integer NOT NULL,
    stop_id text NOT NULL,
    arrival_time text NOT NULL,
    departure_time text NOT NULL,
    arrival_seconds integer NOT NULL,
    departure_seconds integer NOT NULL,
    arrival_day_offset smallint NOT NULL,
    departure_day_offset smallint NOT NULL,
    arrival_clock time without time zone NOT NULL,
    departure_clock time without time zone NOT NULL,
    pickup_type smallint NOT NULL,
    drop_off_type smallint NOT NULL,
    stop_headsign text,
    stop_headsign_raw text,
    shape_dist_traveled double precision,
    timepoint smallint,
    data_nature text NOT NULL,
    CONSTRAINT stop_times_arrival_seconds_check CHECK ((arrival_seconds >= 0)),
    CONSTRAINT stop_times_check CHECK ((departure_seconds >= arrival_seconds)),
    CONSTRAINT stop_times_check1 CHECK ((arrival_day_offset = (arrival_seconds / 86400))),
    CONSTRAINT stop_times_check2 CHECK ((departure_day_offset = (departure_seconds / 86400))),
    CONSTRAINT stop_times_check3 CHECK ((EXTRACT(epoch FROM arrival_clock) = ((arrival_seconds % 86400))::numeric)),
    CONSTRAINT stop_times_check4 CHECK ((EXTRACT(epoch FROM departure_clock) = ((departure_seconds % 86400))::numeric)),
    CONSTRAINT stop_times_check5 CHECK (((arrival_time ~ '^[0-9]{1,2}:[0-5][0-9]:[0-5][0-9]$'::text) AND (EXTRACT(epoch FROM (arrival_time)::interval) = (arrival_seconds)::numeric))),
    CONSTRAINT stop_times_check6 CHECK (((departure_time ~ '^[0-9]{1,2}:[0-5][0-9]:[0-5][0-9]$'::text) AND (EXTRACT(epoch FROM (departure_time)::interval) = (departure_seconds)::numeric))),
    CONSTRAINT stop_times_data_nature_check CHECK ((data_nature = 'scheduled'::text)),
    CONSTRAINT stop_times_drop_off_type_check CHECK (((drop_off_type >= 0) AND (drop_off_type <= 3))),
    CONSTRAINT stop_times_pickup_type_check CHECK (((pickup_type >= 0) AND (pickup_type <= 3))),
    CONSTRAINT stop_times_shape_dist_traveled_check CHECK (((shape_dist_traveled >= (0)::double precision) AND (shape_dist_traveled < 'Infinity'::double precision))),
    CONSTRAINT stop_times_stop_sequence_check CHECK ((stop_sequence >= 0)),
    CONSTRAINT stop_times_timepoint_check CHECK ((timepoint = ANY (ARRAY[0, 1])))
);


--
-- Name: trips; Type: TABLE; Schema: transport; Owner: -
--

CREATE TABLE transport.trips (
    gtfs_version text NOT NULL,
    trip_id text NOT NULL,
    route_id text NOT NULL,
    service_id text NOT NULL,
    direction_id smallint NOT NULL,
    shape_id text,
    trip_headsign text,
    trip_headsign_raw text,
    trip_short_name text,
    trip_short_name_raw text,
    block_id text,
    wheelchair_accessible smallint,
    bikes_allowed smallint,
    stop_count integer NOT NULL,
    distinct_stops integer NOT NULL,
    first_departure_seconds integer NOT NULL,
    last_arrival_seconds integer NOT NULL,
    duration_seconds integer NOT NULL,
    data_nature text NOT NULL,
    CONSTRAINT trips_bikes_allowed_check CHECK (((bikes_allowed >= 0) AND (bikes_allowed <= 2))),
    CONSTRAINT trips_check CHECK (((distinct_stops >= 1) AND (distinct_stops <= stop_count))),
    CONSTRAINT trips_check1 CHECK ((duration_seconds = (last_arrival_seconds - first_departure_seconds))),
    CONSTRAINT trips_data_nature_check CHECK ((data_nature = 'scheduled'::text)),
    CONSTRAINT trips_direction_id_check CHECK ((direction_id = ANY (ARRAY[0, 1]))),
    CONSTRAINT trips_duration_seconds_check CHECK ((duration_seconds >= 0)),
    CONSTRAINT trips_first_departure_seconds_check CHECK ((first_departure_seconds >= 0)),
    CONSTRAINT trips_stop_count_check CHECK ((stop_count >= 2)),
    CONSTRAINT trips_trip_id_check CHECK ((btrim(trip_id) <> ''::text)),
    CONSTRAINT trips_wheelchair_accessible_check CHECK (((wheelchair_accessible >= 0) AND (wheelchair_accessible <= 2)))
);


--
-- Name: v_ridership_passages; Type: VIEW; Schema: analytics; Owner: -
--

CREATE VIEW analytics.v_ridership_passages AS
 SELECT d.dataset_id,
    d.simulation_id,
    (((((p.service_date - '0001-01-01'::date) + 1))::bigint * 1000000000) + p.template_id) AS passage_id,
    p.service_date AS date,
    s.departure_time AS heure,
    t.trip_id,
    t.route_id,
    s.stop_id,
    s.stop_sequence,
    upper(r.mode) AS mode_transport,
    v.modele_vehicule,
    v.capacite_vehicule,
    p.nb_montees,
    transport.service_instant(p.service_date, s.departure_seconds) AS ts,
    'synthetic_ridership'::text AS data_nature
   FROM ((((((simulation.ridership_passages p
     JOIN simulation.ridership_datasets d USING (dataset_id))
     JOIN simulation.passage_templates k USING (dataset_id, template_id))
     JOIN transport.stop_times s ON (((s.gtfs_version = k.gtfs_version) AND (s.trip_id = k.trip_id) AND (s.stop_sequence = k.stop_sequence))))
     JOIN transport.trips t ON (((t.gtfs_version = s.gtfs_version) AND (t.trip_id = s.trip_id))))
     JOIN transport.routes r ON (((r.gtfs_version = t.gtfs_version) AND (r.route_id = t.route_id))))
     JOIN simulation.vehicle_models v USING (modele_id));


--
-- Name: counters; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.counters (
    counter_id text NOT NULL,
    name text,
    lat double precision,
    lon double precision
);


--
-- Name: counts_hourly; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.counts_hourly (
    counter_id text NOT NULL,
    ts timestamp with time zone NOT NULL,
    passages integer,
    status text,
    CONSTRAINT counts_hourly_passages_check CHECK ((passages >= 0)),
    CONSTRAINT counts_hourly_status_check CHECK ((status = ANY (ARRAY['brut'::text, 'corrige'::text, 'valide'::text])))
);


--
-- Name: event_occurrences; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.event_occurrences (
    event_uid bigint NOT NULL,
    begin_ts timestamp with time zone NOT NULL,
    end_ts timestamp with time zone NOT NULL,
    CONSTRAINT event_occurrences_check CHECK ((end_ts >= begin_ts))
);


--
-- Name: event_zone; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.event_zone (
    venue_id bigint NOT NULL,
    sensor_kind text NOT NULL,
    sensor_id text NOT NULL,
    distance_m double precision NOT NULL,
    CONSTRAINT event_zone_sensor_kind_check CHECK ((sensor_kind = ANY (ARRAY['counter'::text, 'lovelo'::text])))
);


--
-- Name: events; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.events (
    event_uid bigint NOT NULL,
    title text NOT NULL,
    description text,
    keywords text[],
    venue_id bigint,
    status text,
    updated_at timestamp with time zone,
    loaded_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: lovelo_stations; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.lovelo_stations (
    station_id text NOT NULL,
    name text,
    lat double precision,
    lon double precision,
    capacity integer
);


--
-- Name: lovelo_status; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.lovelo_status (
    station_id text NOT NULL,
    reported_at timestamp with time zone NOT NULL,
    bikes_available integer,
    docks_available integer,
    is_renting boolean
);


--
-- Name: v_calendrier; Type: VIEW; Schema: public; Owner: -
--

CREATE VIEW public.v_calendrier AS
 WITH bornes AS (
         SELECT counts_hourly.counter_id,
            min(counts_hourly.ts) AS debut,
            max(counts_hourly.ts) AS fin
           FROM public.counts_hourly
          GROUP BY counts_hourly.counter_id
        )
 SELECT b.counter_id,
    h.ts,
    c.passages
   FROM ((bornes b
     CROSS JOIN LATERAL generate_series(b.debut, b.fin, '01:00:00'::interval) h(ts))
     LEFT JOIN public.counts_hourly c ON (((c.counter_id = b.counter_id) AND (c.ts = h.ts))));


--
-- Name: mv_calendrier; Type: MATERIALIZED VIEW; Schema: public; Owner: -
--

CREATE MATERIALIZED VIEW public.mv_calendrier AS
 SELECT counter_id,
    ts,
    passages
   FROM public.v_calendrier
  ORDER BY counter_id, ts
  WITH NO DATA;


--
-- Name: v_comparaison_4sem; Type: VIEW; Schema: public; Owner: -
--

CREATE VIEW public.v_comparaison_4sem AS
 WITH semaines AS (
         SELECT mv_calendrier.counter_id,
            mv_calendrier.ts,
            mv_calendrier.passages,
            lag(mv_calendrier.passages, 168) OVER w AS s1,
            lag(mv_calendrier.passages, 336) OVER w AS s2,
            lag(mv_calendrier.passages, 504) OVER w AS s3,
            lag(mv_calendrier.passages, 672) OVER w AS s4
           FROM public.mv_calendrier
          WINDOW w AS (PARTITION BY mv_calendrier.counter_id ORDER BY mv_calendrier.ts)
        ), reference AS (
         SELECT semaines.counter_id,
            semaines.ts,
            semaines.passages,
            num_nonnulls(semaines.s1, semaines.s2, semaines.s3, semaines.s4) AS nb_semaines,
            (((((COALESCE(semaines.s1, 0) + COALESCE(semaines.s2, 0)) + COALESCE(semaines.s3, 0)) + COALESCE(semaines.s4, 0)))::numeric / (NULLIF(num_nonnulls(semaines.s1, semaines.s2, semaines.s3, semaines.s4), 0))::numeric) AS attendu
           FROM semaines
        )
 SELECT counter_id,
    ts,
    passages AS observe,
    round(attendu, 2) AS attendu,
    nb_semaines,
    round(((passages)::numeric / NULLIF(attendu, (0)::numeric)), 2) AS indice
   FROM reference;


--
-- Name: v_pannes; Type: VIEW; Schema: public; Owner: -
--

CREATE VIEW public.v_pannes AS
 WITH jours AS (
         SELECT mv_calendrier.counter_id,
            date_trunc('day'::text, mv_calendrier.ts) AS jour,
            sum(mv_calendrier.passages) AS total
           FROM public.mv_calendrier
          GROUP BY mv_calendrier.counter_id, (date_trunc('day'::text, mv_calendrier.ts))
         HAVING (count(mv_calendrier.passages) = 24)
        ), activite AS (
         SELECT jours.counter_id,
            percentile_cont((0.5)::double precision) WITHIN GROUP (ORDER BY ((jours.total)::double precision)) AS mediane_jour
           FROM jours
          GROUP BY jours.counter_id
        ), zeros AS (
         SELECT mv_calendrier.counter_id,
            mv_calendrier.ts,
            (mv_calendrier.ts - ((row_number() OVER (PARTITION BY mv_calendrier.counter_id ORDER BY mv_calendrier.ts))::double precision * '01:00:00'::interval)) AS ilot
           FROM public.mv_calendrier
          WHERE (mv_calendrier.passages = 0)
        ), series AS (
         SELECT zeros.counter_id,
            min(zeros.ts) AS debut,
            max(zeros.ts) AS fin,
            count(*) AS heures
           FROM zeros
          GROUP BY zeros.counter_id, zeros.ilot
        )
 SELECT s.counter_id,
    s.debut,
    s.fin,
    s.heures,
    a.mediane_jour
   FROM (series s
     JOIN activite a USING (counter_id))
  WHERE ((s.heures >= 24) AND (a.mediane_jour >= (24)::double precision));


--
-- Name: v_indice_evenement; Type: VIEW; Schema: public; Owner: -
--

CREATE VIEW public.v_indice_evenement AS
 WITH pannes AS MATERIALIZED (
         SELECT v_pannes.counter_id,
            v_pannes.debut,
            v_pannes.fin
           FROM public.v_pannes
        ), occurrences AS (
         SELECT o.event_uid,
            o.begin_ts,
            e.venue_id,
            (o.begin_ts - '01:00:00'::interval) AS debut_fenetre,
            (o.end_ts + '01:00:00'::interval) AS fin_fenetre
           FROM (public.event_occurrences o
             JOIN public.events e USING (event_uid))
          WHERE (e.status IS DISTINCT FROM 'annule'::text)
        ), occupations AS MATERIALIZED (
         SELECT z.sensor_id AS counter_id,
            oc_1.event_uid,
            oc_1.begin_ts,
            oc_1.debut_fenetre,
            oc_1.fin_fenetre
           FROM (occurrences oc_1
             JOIN public.event_zone z ON (((z.venue_id = oc_1.venue_id) AND (z.sensor_kind = 'counter'::text))))
        ), fenetres AS (
         SELECT oc_1.event_uid,
            oc_1.begin_ts,
            oc_1.counter_id,
            s.k,
            (((oc_1.debut_fenetre AT TIME ZONE 'Europe/Paris'::text) - ((s.k)::double precision * '7 days'::interval)) AT TIME ZONE 'Europe/Paris'::text) AS debut_k,
            (((oc_1.fin_fenetre AT TIME ZONE 'Europe/Paris'::text) - ((s.k)::double precision * '7 days'::interval)) AT TIME ZONE 'Europe/Paris'::text) AS fin_k
           FROM (occupations oc_1
             CROSS JOIN generate_series(0, 4) s(k))
        ), heures AS (
         SELECT f.event_uid,
            f.begin_ts,
            f.counter_id,
            f.k,
            f.debut_k,
            f.fin_k,
            c.passages,
            (EXISTS ( SELECT 1
                   FROM pannes p_1
                  WHERE ((p_1.counter_id = f.counter_id) AND ((h.ts >= p_1.debut) AND (h.ts <= p_1.fin))))) AS en_panne
           FROM ((fenetres f
             CROSS JOIN LATERAL generate_series(date_trunc('hour'::text, f.debut_k), f.fin_k, '01:00:00'::interval) h(ts))
             LEFT JOIN public.mv_calendrier c ON (((c.counter_id = f.counter_id) AND (c.ts = h.ts))))
          WHERE (h.ts < f.fin_k)
        ), sommes AS (
         SELECT heures.event_uid,
            heures.begin_ts,
            heures.counter_id,
            heures.k,
            heures.debut_k,
            heures.fin_k,
                CASE
                    WHEN ((count(heures.passages) = count(*)) AND (NOT bool_or(heures.en_panne))) THEN sum(heures.passages)
                    ELSE NULL::bigint
                END AS passages
           FROM heures
          GROUP BY heures.event_uid, heures.begin_ts, heures.counter_id, heures.k, heures.debut_k, heures.fin_k
        ), occupations_jours AS MATERIALIZED (
         SELECT o.counter_id,
            o.event_uid,
            o.begin_ts,
            o.debut_fenetre,
            o.fin_fenetre,
            j.jour
           FROM (occupations o
             CROSS JOIN LATERAL generate_series(date_trunc('day'::text, o.debut_fenetre), o.fin_fenetre, '1 day'::interval) j(jour))
        ), bloquees AS MATERIALIZED (
         SELECT DISTINCT f.event_uid,
            f.begin_ts,
            f.counter_id,
            f.k
           FROM ((fenetres f
             CROSS JOIN LATERAL generate_series(date_trunc('day'::text, f.debut_k), f.fin_k, '1 day'::interval) j(jour))
             JOIN occupations_jours o ON (((o.counter_id = f.counter_id) AND (o.jour = j.jour))))
          WHERE ((f.k > 0) AND ((o.event_uid <> f.event_uid) OR (o.begin_ts <> f.begin_ts)) AND (o.debut_fenetre < f.fin_k) AND (o.fin_fenetre > f.debut_k))
        ), retenues AS (
         SELECT s.event_uid,
            s.begin_ts,
            s.counter_id,
            s.k,
            s.debut_k,
            s.fin_k,
            s.passages
           FROM (sommes s
             LEFT JOIN bloquees b USING (event_uid, begin_ts, counter_id, k))
          WHERE (b.k IS NULL)
        ), par_compteur AS (
         SELECT retenues.event_uid,
            retenues.begin_ts,
            retenues.counter_id,
            max(retenues.passages) FILTER (WHERE (retenues.k = 0)) AS observe,
            avg(retenues.passages) FILTER (WHERE (retenues.k > 0)) AS attendu,
            count(retenues.passages) FILTER (WHERE (retenues.k > 0)) AS nb_semaines
           FROM retenues
          GROUP BY retenues.event_uid, retenues.begin_ts, retenues.counter_id
        )
 SELECT oc.event_uid,
    oc.begin_ts,
    p.counter_id,
    p.observe,
    round(p.attendu, 2) AS attendu,
    COALESCE(p.nb_semaines, (0)::bigint) AS nb_semaines,
    round(((p.observe)::numeric / NULLIF(p.attendu, (0)::numeric)), 2) AS indice
   FROM (occurrences oc
     LEFT JOIN par_compteur p USING (event_uid, begin_ts));


--
-- Name: venues; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.venues (
    venue_id bigint NOT NULL,
    name text NOT NULL,
    name_norm text NOT NULL,
    address text,
    city text,
    lat double precision,
    lon double precision,
    source text NOT NULL
);


--
-- Name: v_couverture; Type: VIEW; Schema: public; Owner: -
--

CREATE VIEW public.v_couverture AS
 WITH capteurs_par_lieu AS (
         SELECT event_zone.venue_id,
            bool_or((event_zone.sensor_kind = 'counter'::text)) AS a_compteur,
            bool_or((event_zone.sensor_kind = 'lovelo'::text)) AS a_station
           FROM public.event_zone
          GROUP BY event_zone.venue_id
        ), avec_indice AS MATERIALIZED (
         SELECT DISTINCT v_indice_evenement.event_uid
           FROM public.v_indice_evenement
          WHERE (v_indice_evenement.indice IS NOT NULL)
        )
 SELECT e.event_uid,
        CASE
            WHEN ((v.lat IS NULL) OR (v.lon IS NULL)) THEN '1. lieu sans coordonn?es'::text
            WHEN (c.venue_id IS NULL) THEN '2. aucun capteur ? proximit?'::text
            WHEN (NOT c.a_compteur) THEN '3. station Lov?lo seulement'::text
            WHEN (i.event_uid IS NULL) THEN '4. compteur, mais aucun indice'::text
            ELSE '5. au moins un indice'::text
        END AS categorie
   FROM (((public.events e
     LEFT JOIN public.venues v USING (venue_id))
     LEFT JOIN capteurs_par_lieu c USING (venue_id))
     LEFT JOIN avec_indice i USING (event_uid))
  WHERE ((e.status IS DISTINCT FROM 'annule'::text) AND (EXISTS ( SELECT 1
           FROM public.event_occurrences o
          WHERE (o.event_uid = e.event_uid))));


--
-- Name: venues_venue_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.venues_venue_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: venues_venue_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.venues_venue_id_seq OWNED BY public.venues.venue_id;


--
-- Name: aggregation_archives; Type: TABLE; Schema: realtime; Owner: -
--

CREATE TABLE realtime.aggregation_archives (
    transformation_version text NOT NULL,
    gtfs_version text NOT NULL,
    source text NOT NULL,
    sha256 text NOT NULL,
    first_collected_at timestamp with time zone NOT NULL,
    positions bigint NOT NULL,
    courses bigint NOT NULL,
    passages bigint NOT NULL,
    aggregated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT aggregation_archives_courses_check CHECK ((courses >= 0)),
    CONSTRAINT aggregation_archives_passages_check CHECK ((passages >= 0)),
    CONSTRAINT aggregation_archives_positions_check CHECK ((positions >= 0)),
    CONSTRAINT aggregation_archives_sha256_check CHECK ((sha256 ~ '^[0-9a-f]{64}$'::text))
);


--
-- Name: collection_metadata; Type: TABLE; Schema: realtime; Owner: -
--

CREATE TABLE realtime.collection_metadata (
    transformation_version text NOT NULL,
    source text NOT NULL,
    provider text NOT NULL,
    sha256 text,
    gtfs_version text NOT NULL,
    feed_timestamp timestamp with time zone,
    data_nature text NOT NULL,
    collection_id text NOT NULL,
    collected_at timestamp with time zone NOT NULL,
    status text NOT NULL,
    http_status bigint,
    raw_bytes bigint,
    compressed_bytes bigint,
    raw_path text,
    entities bigint,
    incrementality bigint,
    deleted_entities bigint,
    feed_age_seconds double precision,
    error text,
    record_json text,
    CONSTRAINT collection_metadata_collection_id_check CHECK ((collection_id ~ '^[0-9a-f]{64}$'::text)),
    CONSTRAINT collection_metadata_data_nature_check CHECK ((data_nature = 'official_realtime'::text)),
    CONSTRAINT collection_metadata_sha256_check CHECK ((sha256 ~ '^[0-9a-f]{64}$'::text))
);


--
-- Name: hourly_metrics; Type: TABLE; Schema: realtime; Owner: -
--

CREATE TABLE realtime.hourly_metrics (
    transformation_version text NOT NULL,
    gtfs_version text NOT NULL,
    source text NOT NULL,
    hour_utc timestamp with time zone NOT NULL,
    kind text NOT NULL,
    mode_transport text,
    route_id text,
    stop_id text,
    observations bigint NOT NULL,
    deleted_count bigint NOT NULL,
    trip_exact_count bigint NOT NULL,
    passage_exact_count bigint NOT NULL,
    coordinate_valid_count bigint NOT NULL,
    trip_delay_count bigint NOT NULL,
    trip_delay_sum bigint NOT NULL,
    arrival_delay_count bigint NOT NULL,
    arrival_delay_sum bigint NOT NULL,
    departure_delay_count bigint NOT NULL,
    departure_delay_sum bigint NOT NULL,
    CONSTRAINT hourly_metrics_arrival_delay_count_check CHECK ((arrival_delay_count >= 0)),
    CONSTRAINT hourly_metrics_check CHECK ((deleted_count <= observations)),
    CONSTRAINT hourly_metrics_check1 CHECK ((trip_exact_count <= (observations - deleted_count))),
    CONSTRAINT hourly_metrics_check2 CHECK ((passage_exact_count <= trip_exact_count)),
    CONSTRAINT hourly_metrics_check3 CHECK ((coordinate_valid_count <= (observations - deleted_count))),
    CONSTRAINT hourly_metrics_check4 CHECK ((trip_delay_count <= (observations - deleted_count))),
    CONSTRAINT hourly_metrics_check5 CHECK ((arrival_delay_count <= (observations - deleted_count))),
    CONSTRAINT hourly_metrics_check6 CHECK ((departure_delay_count <= (observations - deleted_count))),
    CONSTRAINT hourly_metrics_coordinate_valid_count_check CHECK ((coordinate_valid_count >= 0)),
    CONSTRAINT hourly_metrics_deleted_count_check CHECK ((deleted_count >= 0)),
    CONSTRAINT hourly_metrics_departure_delay_count_check CHECK ((departure_delay_count >= 0)),
    CONSTRAINT hourly_metrics_kind_check CHECK ((kind = ANY (ARRAY['position'::text, 'course'::text, 'passage'::text]))),
    CONSTRAINT hourly_metrics_observations_check CHECK ((observations > 0)),
    CONSTRAINT hourly_metrics_passage_exact_count_check CHECK ((passage_exact_count >= 0)),
    CONSTRAINT hourly_metrics_trip_delay_count_check CHECK ((trip_delay_count >= 0)),
    CONSTRAINT hourly_metrics_trip_exact_count_check CHECK ((trip_exact_count >= 0))
);


--
-- Name: import_batches; Type: TABLE; Schema: realtime; Owner: -
--

CREATE TABLE realtime.import_batches (
    batch_id text NOT NULL,
    transformation_version text NOT NULL,
    gtfs_version text NOT NULL,
    gtfs_sha256 text NOT NULL,
    journal_date_utc date NOT NULL,
    journal_sha256 text NOT NULL,
    report jsonb NOT NULL,
    imported_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT import_batches_batch_id_check CHECK ((batch_id ~ '^[0-9a-f]{64}$'::text)),
    CONSTRAINT import_batches_gtfs_sha256_check CHECK ((gtfs_sha256 ~ '^[0-9a-f]{64}$'::text)),
    CONSTRAINT import_batches_journal_sha256_check CHECK ((journal_sha256 ~ '^[0-9a-f]{64}$'::text))
);


--
-- Name: service_alerts; Type: TABLE; Schema: realtime; Owner: -
--

CREATE TABLE realtime.service_alerts (
    transformation_version text NOT NULL,
    source text NOT NULL,
    provider text NOT NULL,
    sha256 text NOT NULL,
    gtfs_version text NOT NULL,
    feed_timestamp timestamp with time zone,
    data_nature text NOT NULL,
    entity_index bigint NOT NULL,
    entity_id text,
    is_deleted boolean NOT NULL,
    title text,
    description text,
    cause text,
    effect text,
    active_period_json text,
    active_period_utc_json text,
    informed_entity_json text,
    alert_json text,
    CONSTRAINT service_alerts_data_nature_check CHECK ((data_nature = 'official_realtime'::text)),
    CONSTRAINT service_alerts_entity_index_check CHECK ((entity_index >= 0)),
    CONSTRAINT service_alerts_sha256_check CHECK ((sha256 ~ '^[0-9a-f]{64}$'::text))
);


--
-- Name: stop_time_updates; Type: TABLE; Schema: realtime; Owner: -
--

CREATE TABLE realtime.stop_time_updates (
    transformation_version text NOT NULL,
    source text NOT NULL,
    provider text NOT NULL,
    sha256 text NOT NULL,
    gtfs_version text NOT NULL,
    feed_timestamp timestamp with time zone,
    data_nature text NOT NULL,
    entity_index bigint NOT NULL,
    entity_id text,
    is_deleted boolean NOT NULL,
    trip_id text,
    route_id text,
    route_id_static text,
    mode_transport text,
    trip_match text,
    direction_id bigint,
    start_date text,
    start_time text,
    trip_relationship text,
    vehicle_id text,
    update_timestamp timestamp with time zone,
    trip_delay bigint,
    stop_id text,
    stop_sequence bigint,
    stop_known boolean,
    passage_match text,
    stop_update_index bigint NOT NULL,
    stop_relationship text,
    arrival_time timestamp with time zone,
    departure_time timestamp with time zone,
    arrival_delay bigint,
    departure_delay bigint,
    arrival_uncertainty bigint,
    departure_uncertainty bigint,
    CONSTRAINT stop_time_updates_data_nature_check CHECK ((data_nature = 'official_realtime'::text)),
    CONSTRAINT stop_time_updates_entity_index_check CHECK ((entity_index >= 0)),
    CONSTRAINT stop_time_updates_sha256_check CHECK ((sha256 ~ '^[0-9a-f]{64}$'::text)),
    CONSTRAINT stop_time_updates_stop_update_index_check CHECK ((stop_update_index >= 0))
);


--
-- Name: trip_updates; Type: TABLE; Schema: realtime; Owner: -
--

CREATE TABLE realtime.trip_updates (
    transformation_version text NOT NULL,
    source text NOT NULL,
    provider text NOT NULL,
    sha256 text NOT NULL,
    gtfs_version text NOT NULL,
    feed_timestamp timestamp with time zone,
    data_nature text NOT NULL,
    entity_index bigint NOT NULL,
    entity_id text,
    is_deleted boolean NOT NULL,
    trip_id text,
    route_id text,
    route_id_static text,
    mode_transport text,
    trip_match text,
    direction_id bigint,
    start_date text,
    start_time text,
    trip_relationship text,
    vehicle_id text,
    update_timestamp timestamp with time zone,
    trip_delay bigint,
    stop_update_count bigint,
    CONSTRAINT trip_updates_data_nature_check CHECK ((data_nature = 'official_realtime'::text)),
    CONSTRAINT trip_updates_entity_index_check CHECK ((entity_index >= 0)),
    CONSTRAINT trip_updates_sha256_check CHECK ((sha256 ~ '^[0-9a-f]{64}$'::text))
);


--
-- Name: v_hourly_metrics; Type: VIEW; Schema: realtime; Owner: -
--

CREATE VIEW realtime.v_hourly_metrics AS
 SELECT transformation_version,
    gtfs_version,
    source,
    hour_utc,
    kind,
    mode_transport,
    route_id,
    stop_id,
    observations,
    deleted_count,
    trip_exact_count,
    passage_exact_count,
    coordinate_valid_count,
    trip_delay_count,
    trip_delay_sum,
    arrival_delay_count,
    arrival_delay_sum,
    departure_delay_count,
    departure_delay_sum,
    round(((trip_delay_sum)::numeric / (NULLIF(trip_delay_count, 0))::numeric), 2) AS mean_trip_delay_s,
    round(((arrival_delay_sum)::numeric / (NULLIF(arrival_delay_count, 0))::numeric), 2) AS mean_arrival_delay_s,
    round(((departure_delay_sum)::numeric / (NULLIF(departure_delay_count, 0))::numeric), 2) AS mean_departure_delay_s,
    'official_realtime_aggregate'::text AS data_nature
   FROM realtime.hourly_metrics;


--
-- Name: vehicle_positions; Type: TABLE; Schema: realtime; Owner: -
--

CREATE TABLE realtime.vehicle_positions (
    transformation_version text NOT NULL,
    source text NOT NULL,
    provider text NOT NULL,
    sha256 text NOT NULL,
    gtfs_version text NOT NULL,
    feed_timestamp timestamp with time zone,
    data_nature text NOT NULL,
    entity_index bigint NOT NULL,
    entity_id text,
    is_deleted boolean NOT NULL,
    trip_id text,
    route_id text,
    route_id_static text,
    mode_transport text,
    trip_match text,
    direction_id bigint,
    start_date text,
    start_time text,
    trip_relationship text,
    stop_id text,
    stop_sequence bigint,
    stop_known boolean,
    passage_match text,
    vehicle_id text,
    vehicle_timestamp timestamp with time zone,
    latitude double precision,
    longitude double precision,
    coordinates_valid boolean,
    bearing double precision,
    speed double precision,
    current_status text,
    occupancy_status text,
    CONSTRAINT vehicle_positions_data_nature_check CHECK ((data_nature = 'official_realtime'::text)),
    CONSTRAINT vehicle_positions_entity_index_check CHECK ((entity_index >= 0)),
    CONSTRAINT vehicle_positions_sha256_check CHECK ((sha256 ~ '^[0-9a-f]{64}$'::text))
);


--
-- Name: calendar_days; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.calendar_days (
    simulation_id bigint NOT NULL,
    gtfs_version text NOT NULL,
    period daterange NOT NULL,
    service_date date NOT NULL,
    source_service_date date,
    method text NOT NULL,
    is_holiday boolean NOT NULL,
    is_school_break boolean NOT NULL,
    data_nature text DEFAULT 'simulated_schedule'::text NOT NULL,
    is_synthetic boolean GENERATED ALWAYS AS (true) STORED,
    CONSTRAINT calendar_days_check CHECK ((service_date <@ period)),
    CONSTRAINT calendar_days_check1 CHECK (((source_service_date IS NULL) = (method = 'may_day_no_service'::text))),
    CONSTRAINT calendar_days_check2 CHECK (((method <> 'same_date'::text) OR (service_date = source_service_date))),
    CONSTRAINT calendar_days_check3 CHECK (((method <> 'same_weekday'::text) OR (EXTRACT(isodow FROM service_date) = EXTRACT(isodow FROM source_service_date)))),
    CONSTRAINT calendar_days_check4 CHECK (((method <> 'may_day_no_service'::text) OR (is_holiday AND (EXTRACT(month FROM service_date) = (5)::numeric) AND (EXTRACT(day FROM service_date) = (1)::numeric)))),
    CONSTRAINT calendar_days_data_nature_check CHECK ((data_nature = 'simulated_schedule'::text)),
    CONSTRAINT calendar_days_method_check CHECK ((method = ANY (ARRAY['same_date'::text, 'same_weekday'::text, 'other_workday'::text, 'holiday'::text, 'holiday_sunday'::text, 'may_day_no_service'::text])))
);


--
-- Name: ridership_datasets_dataset_id_seq; Type: SEQUENCE; Schema: simulation; Owner: -
--

ALTER TABLE simulation.ridership_datasets ALTER COLUMN dataset_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME simulation.ridership_datasets_dataset_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: ridership_passages_2024_01; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.ridership_passages_2024_01 (
    dataset_id bigint NOT NULL,
    service_date date NOT NULL,
    template_id integer NOT NULL,
    modele_id text NOT NULL,
    nb_montees smallint NOT NULL,
    CONSTRAINT ridership_passages_nb_montees_check CHECK (((nb_montees >= 0) AND (nb_montees <= 500)))
);


--
-- Name: ridership_passages_2024_02; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.ridership_passages_2024_02 (
    dataset_id bigint NOT NULL,
    service_date date NOT NULL,
    template_id integer NOT NULL,
    modele_id text NOT NULL,
    nb_montees smallint NOT NULL,
    CONSTRAINT ridership_passages_nb_montees_check CHECK (((nb_montees >= 0) AND (nb_montees <= 500)))
);


--
-- Name: ridership_passages_2024_03; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.ridership_passages_2024_03 (
    dataset_id bigint NOT NULL,
    service_date date NOT NULL,
    template_id integer NOT NULL,
    modele_id text NOT NULL,
    nb_montees smallint NOT NULL,
    CONSTRAINT ridership_passages_nb_montees_check CHECK (((nb_montees >= 0) AND (nb_montees <= 500)))
);


--
-- Name: ridership_passages_2024_04; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.ridership_passages_2024_04 (
    dataset_id bigint NOT NULL,
    service_date date NOT NULL,
    template_id integer NOT NULL,
    modele_id text NOT NULL,
    nb_montees smallint NOT NULL,
    CONSTRAINT ridership_passages_nb_montees_check CHECK (((nb_montees >= 0) AND (nb_montees <= 500)))
);


--
-- Name: ridership_passages_2024_05; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.ridership_passages_2024_05 (
    dataset_id bigint NOT NULL,
    service_date date NOT NULL,
    template_id integer NOT NULL,
    modele_id text NOT NULL,
    nb_montees smallint NOT NULL,
    CONSTRAINT ridership_passages_nb_montees_check CHECK (((nb_montees >= 0) AND (nb_montees <= 500)))
);


--
-- Name: ridership_passages_2024_06; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.ridership_passages_2024_06 (
    dataset_id bigint NOT NULL,
    service_date date NOT NULL,
    template_id integer NOT NULL,
    modele_id text NOT NULL,
    nb_montees smallint NOT NULL,
    CONSTRAINT ridership_passages_nb_montees_check CHECK (((nb_montees >= 0) AND (nb_montees <= 500)))
);


--
-- Name: ridership_passages_2024_07; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.ridership_passages_2024_07 (
    dataset_id bigint NOT NULL,
    service_date date NOT NULL,
    template_id integer NOT NULL,
    modele_id text NOT NULL,
    nb_montees smallint NOT NULL,
    CONSTRAINT ridership_passages_nb_montees_check CHECK (((nb_montees >= 0) AND (nb_montees <= 500)))
);


--
-- Name: ridership_passages_2024_08; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.ridership_passages_2024_08 (
    dataset_id bigint NOT NULL,
    service_date date NOT NULL,
    template_id integer NOT NULL,
    modele_id text NOT NULL,
    nb_montees smallint NOT NULL,
    CONSTRAINT ridership_passages_nb_montees_check CHECK (((nb_montees >= 0) AND (nb_montees <= 500)))
);


--
-- Name: ridership_passages_2024_09; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.ridership_passages_2024_09 (
    dataset_id bigint NOT NULL,
    service_date date NOT NULL,
    template_id integer NOT NULL,
    modele_id text NOT NULL,
    nb_montees smallint NOT NULL,
    CONSTRAINT ridership_passages_nb_montees_check CHECK (((nb_montees >= 0) AND (nb_montees <= 500)))
);


--
-- Name: ridership_passages_2024_10; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.ridership_passages_2024_10 (
    dataset_id bigint NOT NULL,
    service_date date NOT NULL,
    template_id integer NOT NULL,
    modele_id text NOT NULL,
    nb_montees smallint NOT NULL,
    CONSTRAINT ridership_passages_nb_montees_check CHECK (((nb_montees >= 0) AND (nb_montees <= 500)))
);


--
-- Name: ridership_passages_2024_11; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.ridership_passages_2024_11 (
    dataset_id bigint NOT NULL,
    service_date date NOT NULL,
    template_id integer NOT NULL,
    modele_id text NOT NULL,
    nb_montees smallint NOT NULL,
    CONSTRAINT ridership_passages_nb_montees_check CHECK (((nb_montees >= 0) AND (nb_montees <= 500)))
);


--
-- Name: ridership_passages_2024_12; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.ridership_passages_2024_12 (
    dataset_id bigint NOT NULL,
    service_date date NOT NULL,
    template_id integer NOT NULL,
    modele_id text NOT NULL,
    nb_montees smallint NOT NULL,
    CONSTRAINT ridership_passages_nb_montees_check CHECK (((nb_montees >= 0) AND (nb_montees <= 500)))
);


--
-- Name: ridership_passages_2025_01; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.ridership_passages_2025_01 (
    dataset_id bigint NOT NULL,
    service_date date NOT NULL,
    template_id integer NOT NULL,
    modele_id text NOT NULL,
    nb_montees smallint NOT NULL,
    CONSTRAINT ridership_passages_nb_montees_check CHECK (((nb_montees >= 0) AND (nb_montees <= 500)))
);


--
-- Name: ridership_passages_2025_02; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.ridership_passages_2025_02 (
    dataset_id bigint NOT NULL,
    service_date date NOT NULL,
    template_id integer NOT NULL,
    modele_id text NOT NULL,
    nb_montees smallint NOT NULL,
    CONSTRAINT ridership_passages_nb_montees_check CHECK (((nb_montees >= 0) AND (nb_montees <= 500)))
);


--
-- Name: ridership_passages_2025_03; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.ridership_passages_2025_03 (
    dataset_id bigint NOT NULL,
    service_date date NOT NULL,
    template_id integer NOT NULL,
    modele_id text NOT NULL,
    nb_montees smallint NOT NULL,
    CONSTRAINT ridership_passages_nb_montees_check CHECK (((nb_montees >= 0) AND (nb_montees <= 500)))
);


--
-- Name: ridership_passages_2025_04; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.ridership_passages_2025_04 (
    dataset_id bigint NOT NULL,
    service_date date NOT NULL,
    template_id integer NOT NULL,
    modele_id text NOT NULL,
    nb_montees smallint NOT NULL,
    CONSTRAINT ridership_passages_nb_montees_check CHECK (((nb_montees >= 0) AND (nb_montees <= 500)))
);


--
-- Name: ridership_passages_2025_05; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.ridership_passages_2025_05 (
    dataset_id bigint NOT NULL,
    service_date date NOT NULL,
    template_id integer NOT NULL,
    modele_id text NOT NULL,
    nb_montees smallint NOT NULL,
    CONSTRAINT ridership_passages_nb_montees_check CHECK (((nb_montees >= 0) AND (nb_montees <= 500)))
);


--
-- Name: ridership_passages_2025_06; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.ridership_passages_2025_06 (
    dataset_id bigint NOT NULL,
    service_date date NOT NULL,
    template_id integer NOT NULL,
    modele_id text NOT NULL,
    nb_montees smallint NOT NULL,
    CONSTRAINT ridership_passages_nb_montees_check CHECK (((nb_montees >= 0) AND (nb_montees <= 500)))
);


--
-- Name: ridership_passages_2025_07; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.ridership_passages_2025_07 (
    dataset_id bigint NOT NULL,
    service_date date NOT NULL,
    template_id integer NOT NULL,
    modele_id text NOT NULL,
    nb_montees smallint NOT NULL,
    CONSTRAINT ridership_passages_nb_montees_check CHECK (((nb_montees >= 0) AND (nb_montees <= 500)))
);


--
-- Name: ridership_passages_2025_08; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.ridership_passages_2025_08 (
    dataset_id bigint NOT NULL,
    service_date date NOT NULL,
    template_id integer NOT NULL,
    modele_id text NOT NULL,
    nb_montees smallint NOT NULL,
    CONSTRAINT ridership_passages_nb_montees_check CHECK (((nb_montees >= 0) AND (nb_montees <= 500)))
);


--
-- Name: ridership_passages_2025_09; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.ridership_passages_2025_09 (
    dataset_id bigint NOT NULL,
    service_date date NOT NULL,
    template_id integer NOT NULL,
    modele_id text NOT NULL,
    nb_montees smallint NOT NULL,
    CONSTRAINT ridership_passages_nb_montees_check CHECK (((nb_montees >= 0) AND (nb_montees <= 500)))
);


--
-- Name: ridership_passages_2025_10; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.ridership_passages_2025_10 (
    dataset_id bigint NOT NULL,
    service_date date NOT NULL,
    template_id integer NOT NULL,
    modele_id text NOT NULL,
    nb_montees smallint NOT NULL,
    CONSTRAINT ridership_passages_nb_montees_check CHECK (((nb_montees >= 0) AND (nb_montees <= 500)))
);


--
-- Name: ridership_passages_2025_11; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.ridership_passages_2025_11 (
    dataset_id bigint NOT NULL,
    service_date date NOT NULL,
    template_id integer NOT NULL,
    modele_id text NOT NULL,
    nb_montees smallint NOT NULL,
    CONSTRAINT ridership_passages_nb_montees_check CHECK (((nb_montees >= 0) AND (nb_montees <= 500)))
);


--
-- Name: ridership_passages_2025_12; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.ridership_passages_2025_12 (
    dataset_id bigint NOT NULL,
    service_date date NOT NULL,
    template_id integer NOT NULL,
    modele_id text NOT NULL,
    nb_montees smallint NOT NULL,
    CONSTRAINT ridership_passages_nb_montees_check CHECK (((nb_montees >= 0) AND (nb_montees <= 500)))
);


--
-- Name: ridership_passages_2026_01; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.ridership_passages_2026_01 (
    dataset_id bigint NOT NULL,
    service_date date NOT NULL,
    template_id integer NOT NULL,
    modele_id text NOT NULL,
    nb_montees smallint NOT NULL,
    CONSTRAINT ridership_passages_nb_montees_check CHECK (((nb_montees >= 0) AND (nb_montees <= 500)))
);


--
-- Name: ridership_passages_2026_02; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.ridership_passages_2026_02 (
    dataset_id bigint NOT NULL,
    service_date date NOT NULL,
    template_id integer NOT NULL,
    modele_id text NOT NULL,
    nb_montees smallint NOT NULL,
    CONSTRAINT ridership_passages_nb_montees_check CHECK (((nb_montees >= 0) AND (nb_montees <= 500)))
);


--
-- Name: ridership_passages_2026_03; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.ridership_passages_2026_03 (
    dataset_id bigint NOT NULL,
    service_date date NOT NULL,
    template_id integer NOT NULL,
    modele_id text NOT NULL,
    nb_montees smallint NOT NULL,
    CONSTRAINT ridership_passages_nb_montees_check CHECK (((nb_montees >= 0) AND (nb_montees <= 500)))
);


--
-- Name: ridership_passages_2026_04; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.ridership_passages_2026_04 (
    dataset_id bigint NOT NULL,
    service_date date NOT NULL,
    template_id integer NOT NULL,
    modele_id text NOT NULL,
    nb_montees smallint NOT NULL,
    CONSTRAINT ridership_passages_nb_montees_check CHECK (((nb_montees >= 0) AND (nb_montees <= 500)))
);


--
-- Name: ridership_passages_2026_05; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.ridership_passages_2026_05 (
    dataset_id bigint NOT NULL,
    service_date date NOT NULL,
    template_id integer NOT NULL,
    modele_id text NOT NULL,
    nb_montees smallint NOT NULL,
    CONSTRAINT ridership_passages_nb_montees_check CHECK (((nb_montees >= 0) AND (nb_montees <= 500)))
);


--
-- Name: ridership_passages_2026_06; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.ridership_passages_2026_06 (
    dataset_id bigint NOT NULL,
    service_date date NOT NULL,
    template_id integer NOT NULL,
    modele_id text NOT NULL,
    nb_montees smallint NOT NULL,
    CONSTRAINT ridership_passages_nb_montees_check CHECK (((nb_montees >= 0) AND (nb_montees <= 500)))
);


--
-- Name: ridership_passages_2026_07; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.ridership_passages_2026_07 (
    dataset_id bigint NOT NULL,
    service_date date NOT NULL,
    template_id integer NOT NULL,
    modele_id text NOT NULL,
    nb_montees smallint NOT NULL,
    CONSTRAINT ridership_passages_nb_montees_check CHECK (((nb_montees >= 0) AND (nb_montees <= 500)))
);


--
-- Name: ridership_passages_2026_08; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.ridership_passages_2026_08 (
    dataset_id bigint NOT NULL,
    service_date date NOT NULL,
    template_id integer NOT NULL,
    modele_id text NOT NULL,
    nb_montees smallint NOT NULL,
    CONSTRAINT ridership_passages_nb_montees_check CHECK (((nb_montees >= 0) AND (nb_montees <= 500)))
);


--
-- Name: ridership_passages_2026_09; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.ridership_passages_2026_09 (
    dataset_id bigint NOT NULL,
    service_date date NOT NULL,
    template_id integer NOT NULL,
    modele_id text NOT NULL,
    nb_montees smallint NOT NULL,
    CONSTRAINT ridership_passages_nb_montees_check CHECK (((nb_montees >= 0) AND (nb_montees <= 500)))
);


--
-- Name: ridership_passages_2026_10; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.ridership_passages_2026_10 (
    dataset_id bigint NOT NULL,
    service_date date NOT NULL,
    template_id integer NOT NULL,
    modele_id text NOT NULL,
    nb_montees smallint NOT NULL,
    CONSTRAINT ridership_passages_nb_montees_check CHECK (((nb_montees >= 0) AND (nb_montees <= 500)))
);


--
-- Name: ridership_passages_2026_11; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.ridership_passages_2026_11 (
    dataset_id bigint NOT NULL,
    service_date date NOT NULL,
    template_id integer NOT NULL,
    modele_id text NOT NULL,
    nb_montees smallint NOT NULL,
    CONSTRAINT ridership_passages_nb_montees_check CHECK (((nb_montees >= 0) AND (nb_montees <= 500)))
);


--
-- Name: ridership_passages_2026_12; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.ridership_passages_2026_12 (
    dataset_id bigint NOT NULL,
    service_date date NOT NULL,
    template_id integer NOT NULL,
    modele_id text NOT NULL,
    nb_montees smallint NOT NULL,
    CONSTRAINT ridership_passages_nb_montees_check CHECK (((nb_montees >= 0) AND (nb_montees <= 500)))
);


--
-- Name: runs; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.runs (
    simulation_id bigint NOT NULL,
    gtfs_version text NOT NULL,
    scenario text NOT NULL,
    seed bigint NOT NULL,
    generator_version text NOT NULL,
    parameters jsonb NOT NULL,
    period daterange NOT NULL,
    generated_at timestamp with time zone DEFAULT now() NOT NULL,
    historical_network_reconstructed boolean DEFAULT true NOT NULL,
    data_nature text DEFAULT 'synthetic'::text NOT NULL,
    CONSTRAINT runs_data_nature_check CHECK ((data_nature = 'synthetic'::text)),
    CONSTRAINT runs_generator_version_check CHECK ((btrim(generator_version) <> ''::text)),
    CONSTRAINT runs_historical_network_reconstructed_check CHECK (historical_network_reconstructed),
    CONSTRAINT runs_parameters_check CHECK ((jsonb_typeof(parameters) = 'object'::text)),
    CONSTRAINT runs_period_check CHECK (((NOT isempty(period)) AND (NOT lower_inf(period)) AND (NOT upper_inf(period)) AND isfinite(lower(period)) AND isfinite(upper(period)))),
    CONSTRAINT runs_scenario_check CHECK ((btrim(scenario) <> ''::text))
);


--
-- Name: runs_simulation_id_seq; Type: SEQUENCE; Schema: simulation; Owner: -
--

ALTER TABLE simulation.runs ALTER COLUMN simulation_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME simulation.runs_simulation_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: service_dates; Type: TABLE; Schema: simulation; Owner: -
--

CREATE TABLE simulation.service_dates (
    simulation_id bigint NOT NULL,
    gtfs_version text NOT NULL,
    period daterange NOT NULL,
    service_date date NOT NULL,
    service_id text NOT NULL,
    source_service_date date NOT NULL,
    source_active boolean GENERATED ALWAYS AS (true) STORED,
    data_nature text DEFAULT 'simulated_schedule'::text NOT NULL,
    CONSTRAINT service_dates_check CHECK ((service_date <@ period)),
    CONSTRAINT service_dates_data_nature_check CHECK ((data_nature = 'simulated_schedule'::text))
);


--
-- Name: v_service_routes; Type: VIEW; Schema: simulation; Owner: -
--

CREATE VIEW simulation.v_service_routes AS
 WITH offre AS (
         SELECT trips.gtfs_version,
            trips.service_id,
            trips.route_id,
            count(*) AS projected_trips,
            min(trips.first_departure_seconds) AS first_departure_seconds,
            max(trips.last_arrival_seconds) AS last_arrival_seconds
           FROM transport.trips
          GROUP BY trips.gtfs_version, trips.service_id, trips.route_id
        )
 SELECT d.simulation_id,
    d.gtfs_version,
    d.service_date,
    d.source_service_date,
    d.service_id,
    o.route_id,
    o.projected_trips,
    o.first_departure_seconds,
    o.last_arrival_seconds,
    d.data_nature,
    true AS is_synthetic
   FROM (((simulation.service_dates d
     JOIN simulation.calendar_days j USING (simulation_id, gtfs_version, service_date, source_service_date))
     JOIN simulation.runs r USING (simulation_id, gtfs_version))
     JOIN offre o USING (gtfs_version, service_id))
  WHERE (d.service_date >= COALESCE((((r.parameters -> 'route_start_dates'::text) ->> o.route_id))::date, '-infinity'::date));


--
-- Name: v_line_calendar; Type: VIEW; Schema: simulation; Owner: -
--

CREATE VIEW simulation.v_line_calendar AS
 WITH quotidien AS (
         SELECT v_service_routes.simulation_id,
            v_service_routes.gtfs_version,
            v_service_routes.service_date,
            v_service_routes.source_service_date,
            v_service_routes.route_id,
            (sum(v_service_routes.projected_trips))::bigint AS projected_trips,
            min(v_service_routes.first_departure_seconds) AS first_departure_seconds,
            max(v_service_routes.last_arrival_seconds) AS last_arrival_seconds
           FROM simulation.v_service_routes
          GROUP BY v_service_routes.simulation_id, v_service_routes.gtfs_version, v_service_routes.service_date, v_service_routes.source_service_date, v_service_routes.route_id
        )
 SELECT q.simulation_id,
    q.gtfs_version,
    q.service_date,
    q.source_service_date,
    q.route_id,
    q.projected_trips,
    q.first_departure_seconds,
    q.last_arrival_seconds,
    r.mode,
    r.agency_id,
    (q.last_arrival_seconds - q.first_departure_seconds) AS amplitude_seconds,
    transport.service_instant(q.service_date, q.first_departure_seconds) AS first_departure_utc,
    transport.service_instant(q.service_date, q.last_arrival_seconds) AS last_arrival_utc,
    'simulated_schedule'::text AS data_nature,
    true AS is_synthetic
   FROM (quotidien q
     JOIN transport.routes r USING (gtfs_version, route_id));


--
-- Name: agencies; Type: TABLE; Schema: transport; Owner: -
--

CREATE TABLE transport.agencies (
    gtfs_version text NOT NULL,
    agency_id text NOT NULL,
    agency_name text NOT NULL,
    agency_name_raw text,
    agency_url text,
    agency_timezone text NOT NULL,
    agency_lang text,
    agency_phone text,
    agency_fare_url text,
    agency_email text,
    data_nature text NOT NULL,
    CONSTRAINT agencies_agency_id_check CHECK ((btrim(agency_id) <> ''::text)),
    CONSTRAINT agencies_agency_timezone_check CHECK ((agency_timezone = 'Europe/Paris'::text)),
    CONSTRAINT agencies_data_nature_check CHECK ((data_nature = 'official_reference'::text))
);


--
-- Name: feeds; Type: TABLE; Schema: transport; Owner: -
--

CREATE TABLE transport.feeds (
    gtfs_version text NOT NULL,
    feed_version text NOT NULL,
    feed_publisher_name text,
    feed_publisher_url text,
    feed_lang text,
    feed_start_date date NOT NULL,
    feed_end_date date NOT NULL,
    source_archive text NOT NULL,
    source_sha256 text NOT NULL,
    source_url text NOT NULL,
    imported_at timestamp with time zone DEFAULT now() NOT NULL,
    data_nature text NOT NULL,
    CONSTRAINT feeds_check CHECK ((feed_version = gtfs_version)),
    CONSTRAINT feeds_check1 CHECK ((feed_end_date >= feed_start_date)),
    CONSTRAINT feeds_data_nature_check CHECK ((data_nature = 'official_reference'::text)),
    CONSTRAINT feeds_gtfs_version_check CHECK ((btrim(gtfs_version) <> ''::text)),
    CONSTRAINT feeds_source_archive_check CHECK ((btrim(source_archive) <> ''::text)),
    CONSTRAINT feeds_source_sha256_check CHECK ((source_sha256 ~ '^[0-9a-f]{64}$'::text)),
    CONSTRAINT feeds_source_url_check CHECK ((btrim(source_url) <> ''::text))
);


--
-- Name: line_calendar; Type: TABLE; Schema: transport; Owner: -
--

CREATE TABLE transport.line_calendar (
    gtfs_version text NOT NULL,
    route_id text NOT NULL,
    service_date date NOT NULL,
    scheduled_trips integer NOT NULL,
    first_departure_seconds integer NOT NULL,
    last_arrival_seconds integer NOT NULL,
    amplitude_seconds integer NOT NULL,
    first_departure_utc timestamp with time zone NOT NULL,
    last_arrival_utc timestamp with time zone NOT NULL,
    data_nature text NOT NULL,
    CONSTRAINT line_calendar_amplitude_seconds_check CHECK ((amplitude_seconds >= 0)),
    CONSTRAINT line_calendar_check CHECK ((amplitude_seconds = (last_arrival_seconds - first_departure_seconds))),
    CONSTRAINT line_calendar_check1 CHECK ((first_departure_utc = transport.service_instant(service_date, first_departure_seconds))),
    CONSTRAINT line_calendar_check2 CHECK ((last_arrival_utc = transport.service_instant(service_date, last_arrival_seconds))),
    CONSTRAINT line_calendar_data_nature_check CHECK ((data_nature = 'scheduled'::text)),
    CONSTRAINT line_calendar_first_departure_seconds_check CHECK ((first_departure_seconds >= 0)),
    CONSTRAINT line_calendar_scheduled_trips_check CHECK ((scheduled_trips > 0))
);


--
-- Name: service_dates; Type: TABLE; Schema: transport; Owner: -
--

CREATE TABLE transport.service_dates (
    gtfs_version text NOT NULL,
    service_id text NOT NULL,
    service_date date NOT NULL,
    exception_type smallint,
    is_active boolean NOT NULL,
    day_of_week smallint NOT NULL,
    is_weekend boolean NOT NULL,
    month smallint NOT NULL,
    year smallint NOT NULL,
    data_nature text NOT NULL,
    CONSTRAINT service_dates_check CHECK ((is_active = (exception_type IS DISTINCT FROM 2))),
    CONSTRAINT service_dates_check1 CHECK (((day_of_week)::numeric = EXTRACT(isodow FROM service_date))),
    CONSTRAINT service_dates_check2 CHECK ((is_weekend = (day_of_week >= 6))),
    CONSTRAINT service_dates_check3 CHECK (((month)::numeric = EXTRACT(month FROM service_date))),
    CONSTRAINT service_dates_check4 CHECK (((year)::numeric = EXTRACT(year FROM service_date))),
    CONSTRAINT service_dates_data_nature_check CHECK ((data_nature = 'scheduled'::text)),
    CONSTRAINT service_dates_exception_type_check CHECK ((exception_type = ANY (ARRAY[1, 2])))
);


--
-- Name: services; Type: TABLE; Schema: transport; Owner: -
--

CREATE TABLE transport.services (
    gtfs_version text NOT NULL,
    service_id text NOT NULL,
    CONSTRAINT services_service_id_check CHECK ((btrim(service_id) <> ''::text))
);


--
-- Name: shape_ids; Type: TABLE; Schema: transport; Owner: -
--

CREATE TABLE transport.shape_ids (
    gtfs_version text NOT NULL,
    shape_id text NOT NULL,
    CONSTRAINT shape_ids_shape_id_check CHECK ((btrim(shape_id) <> ''::text))
);


--
-- Name: shapes; Type: TABLE; Schema: transport; Owner: -
--

CREATE TABLE transport.shapes (
    gtfs_version text NOT NULL,
    shape_id text NOT NULL,
    shape_pt_sequence integer NOT NULL,
    shape_pt_lat double precision NOT NULL,
    shape_pt_lon double precision NOT NULL,
    shape_dist_traveled double precision,
    data_nature text NOT NULL,
    CONSTRAINT shapes_data_nature_check CHECK ((data_nature = 'official_reference'::text)),
    CONSTRAINT shapes_shape_dist_traveled_check CHECK (((shape_dist_traveled >= (0)::double precision) AND (shape_dist_traveled < 'Infinity'::double precision))),
    CONSTRAINT shapes_shape_pt_lat_check CHECK (((shape_pt_lat >= ('-90'::integer)::double precision) AND (shape_pt_lat <= (90)::double precision))),
    CONSTRAINT shapes_shape_pt_lon_check CHECK (((shape_pt_lon >= ('-180'::integer)::double precision) AND (shape_pt_lon <= (180)::double precision))),
    CONSTRAINT shapes_shape_pt_sequence_check CHECK ((shape_pt_sequence >= 0))
);


--
-- Name: stops; Type: TABLE; Schema: transport; Owner: -
--

CREATE TABLE transport.stops (
    gtfs_version text NOT NULL,
    stop_id text NOT NULL,
    stop_code text,
    stop_name text NOT NULL,
    stop_name_raw text,
    stop_desc text,
    stop_desc_raw text,
    stop_lat double precision NOT NULL,
    stop_lon double precision NOT NULL,
    zone_id text,
    stop_url text,
    stop_timezone text,
    location_type smallint NOT NULL,
    wheelchair_boarding smallint,
    parent_station text,
    station_id text NOT NULL,
    station_route_count integer NOT NULL,
    station_outgoing_transfers integer NOT NULL,
    data_nature text NOT NULL,
    platform_id text GENERATED ALWAYS AS (
CASE
    WHEN (location_type = 0) THEN stop_id
    ELSE NULL::text
END) STORED,
    parent_id text GENERATED ALWAYS AS (
CASE
    WHEN (location_type = 1) THEN stop_id
    ELSE NULL::text
END) STORED,
    CONSTRAINT stops_check CHECK ((station_id = COALESCE(parent_station, stop_id))),
    CONSTRAINT stops_check1 CHECK (((location_type = 0) OR (parent_station IS NULL))),
    CONSTRAINT stops_data_nature_check CHECK ((data_nature = 'official_reference'::text)),
    CONSTRAINT stops_location_type_check CHECK ((location_type = ANY (ARRAY[0, 1]))),
    CONSTRAINT stops_station_outgoing_transfers_check CHECK ((station_outgoing_transfers >= 0)),
    CONSTRAINT stops_station_route_count_check CHECK ((station_route_count >= 0)),
    CONSTRAINT stops_stop_id_check CHECK ((btrim(stop_id) <> ''::text)),
    CONSTRAINT stops_stop_lat_check CHECK (((stop_lat >= ('-90'::integer)::double precision) AND (stop_lat <= (90)::double precision))),
    CONSTRAINT stops_stop_lon_check CHECK (((stop_lon >= ('-180'::integer)::double precision) AND (stop_lon <= (180)::double precision))),
    CONSTRAINT stops_wheelchair_boarding_check CHECK (((wheelchair_boarding >= 0) AND (wheelchair_boarding <= 2)))
);


--
-- Name: transfers; Type: TABLE; Schema: transport; Owner: -
--

CREATE TABLE transport.transfers (
    gtfs_version text NOT NULL,
    from_stop_id text NOT NULL,
    to_stop_id text NOT NULL,
    transfer_type smallint NOT NULL,
    min_transfer_time integer,
    data_nature text NOT NULL,
    CONSTRAINT transfers_check CHECK (((transfer_type <> 2) OR (min_transfer_time IS NOT NULL))),
    CONSTRAINT transfers_data_nature_check CHECK ((data_nature = 'official_reference'::text)),
    CONSTRAINT transfers_min_transfer_time_check CHECK ((min_transfer_time >= 0)),
    CONSTRAINT transfers_transfer_type_check CHECK (((transfer_type >= 0) AND (transfer_type <= 3)))
);


--
-- Name: venue_stops; Type: TABLE; Schema: transport; Owner: -
--

CREATE TABLE transport.venue_stops (
    gtfs_version text NOT NULL,
    venue_id bigint NOT NULL,
    stop_id text NOT NULL,
    distance_m double precision NOT NULL,
    CONSTRAINT venue_stops_distance_m_check CHECK (((distance_m >= (0)::double precision) AND (distance_m < 'Infinity'::double precision)))
);


--
-- Name: ridership_passages_2024_01; Type: TABLE ATTACH; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages ATTACH PARTITION simulation.ridership_passages_2024_01 FOR VALUES FROM ('2024-01-01') TO ('2024-02-01');


--
-- Name: ridership_passages_2024_02; Type: TABLE ATTACH; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages ATTACH PARTITION simulation.ridership_passages_2024_02 FOR VALUES FROM ('2024-02-01') TO ('2024-03-01');


--
-- Name: ridership_passages_2024_03; Type: TABLE ATTACH; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages ATTACH PARTITION simulation.ridership_passages_2024_03 FOR VALUES FROM ('2024-03-01') TO ('2024-04-01');


--
-- Name: ridership_passages_2024_04; Type: TABLE ATTACH; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages ATTACH PARTITION simulation.ridership_passages_2024_04 FOR VALUES FROM ('2024-04-01') TO ('2024-05-01');


--
-- Name: ridership_passages_2024_05; Type: TABLE ATTACH; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages ATTACH PARTITION simulation.ridership_passages_2024_05 FOR VALUES FROM ('2024-05-01') TO ('2024-06-01');


--
-- Name: ridership_passages_2024_06; Type: TABLE ATTACH; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages ATTACH PARTITION simulation.ridership_passages_2024_06 FOR VALUES FROM ('2024-06-01') TO ('2024-07-01');


--
-- Name: ridership_passages_2024_07; Type: TABLE ATTACH; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages ATTACH PARTITION simulation.ridership_passages_2024_07 FOR VALUES FROM ('2024-07-01') TO ('2024-08-01');


--
-- Name: ridership_passages_2024_08; Type: TABLE ATTACH; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages ATTACH PARTITION simulation.ridership_passages_2024_08 FOR VALUES FROM ('2024-08-01') TO ('2024-09-01');


--
-- Name: ridership_passages_2024_09; Type: TABLE ATTACH; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages ATTACH PARTITION simulation.ridership_passages_2024_09 FOR VALUES FROM ('2024-09-01') TO ('2024-10-01');


--
-- Name: ridership_passages_2024_10; Type: TABLE ATTACH; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages ATTACH PARTITION simulation.ridership_passages_2024_10 FOR VALUES FROM ('2024-10-01') TO ('2024-11-01');


--
-- Name: ridership_passages_2024_11; Type: TABLE ATTACH; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages ATTACH PARTITION simulation.ridership_passages_2024_11 FOR VALUES FROM ('2024-11-01') TO ('2024-12-01');


--
-- Name: ridership_passages_2024_12; Type: TABLE ATTACH; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages ATTACH PARTITION simulation.ridership_passages_2024_12 FOR VALUES FROM ('2024-12-01') TO ('2025-01-01');


--
-- Name: ridership_passages_2025_01; Type: TABLE ATTACH; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages ATTACH PARTITION simulation.ridership_passages_2025_01 FOR VALUES FROM ('2025-01-01') TO ('2025-02-01');


--
-- Name: ridership_passages_2025_02; Type: TABLE ATTACH; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages ATTACH PARTITION simulation.ridership_passages_2025_02 FOR VALUES FROM ('2025-02-01') TO ('2025-03-01');


--
-- Name: ridership_passages_2025_03; Type: TABLE ATTACH; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages ATTACH PARTITION simulation.ridership_passages_2025_03 FOR VALUES FROM ('2025-03-01') TO ('2025-04-01');


--
-- Name: ridership_passages_2025_04; Type: TABLE ATTACH; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages ATTACH PARTITION simulation.ridership_passages_2025_04 FOR VALUES FROM ('2025-04-01') TO ('2025-05-01');


--
-- Name: ridership_passages_2025_05; Type: TABLE ATTACH; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages ATTACH PARTITION simulation.ridership_passages_2025_05 FOR VALUES FROM ('2025-05-01') TO ('2025-06-01');


--
-- Name: ridership_passages_2025_06; Type: TABLE ATTACH; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages ATTACH PARTITION simulation.ridership_passages_2025_06 FOR VALUES FROM ('2025-06-01') TO ('2025-07-01');


--
-- Name: ridership_passages_2025_07; Type: TABLE ATTACH; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages ATTACH PARTITION simulation.ridership_passages_2025_07 FOR VALUES FROM ('2025-07-01') TO ('2025-08-01');


--
-- Name: ridership_passages_2025_08; Type: TABLE ATTACH; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages ATTACH PARTITION simulation.ridership_passages_2025_08 FOR VALUES FROM ('2025-08-01') TO ('2025-09-01');


--
-- Name: ridership_passages_2025_09; Type: TABLE ATTACH; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages ATTACH PARTITION simulation.ridership_passages_2025_09 FOR VALUES FROM ('2025-09-01') TO ('2025-10-01');


--
-- Name: ridership_passages_2025_10; Type: TABLE ATTACH; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages ATTACH PARTITION simulation.ridership_passages_2025_10 FOR VALUES FROM ('2025-10-01') TO ('2025-11-01');


--
-- Name: ridership_passages_2025_11; Type: TABLE ATTACH; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages ATTACH PARTITION simulation.ridership_passages_2025_11 FOR VALUES FROM ('2025-11-01') TO ('2025-12-01');


--
-- Name: ridership_passages_2025_12; Type: TABLE ATTACH; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages ATTACH PARTITION simulation.ridership_passages_2025_12 FOR VALUES FROM ('2025-12-01') TO ('2026-01-01');


--
-- Name: ridership_passages_2026_01; Type: TABLE ATTACH; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages ATTACH PARTITION simulation.ridership_passages_2026_01 FOR VALUES FROM ('2026-01-01') TO ('2026-02-01');


--
-- Name: ridership_passages_2026_02; Type: TABLE ATTACH; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages ATTACH PARTITION simulation.ridership_passages_2026_02 FOR VALUES FROM ('2026-02-01') TO ('2026-03-01');


--
-- Name: ridership_passages_2026_03; Type: TABLE ATTACH; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages ATTACH PARTITION simulation.ridership_passages_2026_03 FOR VALUES FROM ('2026-03-01') TO ('2026-04-01');


--
-- Name: ridership_passages_2026_04; Type: TABLE ATTACH; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages ATTACH PARTITION simulation.ridership_passages_2026_04 FOR VALUES FROM ('2026-04-01') TO ('2026-05-01');


--
-- Name: ridership_passages_2026_05; Type: TABLE ATTACH; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages ATTACH PARTITION simulation.ridership_passages_2026_05 FOR VALUES FROM ('2026-05-01') TO ('2026-06-01');


--
-- Name: ridership_passages_2026_06; Type: TABLE ATTACH; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages ATTACH PARTITION simulation.ridership_passages_2026_06 FOR VALUES FROM ('2026-06-01') TO ('2026-07-01');


--
-- Name: ridership_passages_2026_07; Type: TABLE ATTACH; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages ATTACH PARTITION simulation.ridership_passages_2026_07 FOR VALUES FROM ('2026-07-01') TO ('2026-08-01');


--
-- Name: ridership_passages_2026_08; Type: TABLE ATTACH; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages ATTACH PARTITION simulation.ridership_passages_2026_08 FOR VALUES FROM ('2026-08-01') TO ('2026-09-01');


--
-- Name: ridership_passages_2026_09; Type: TABLE ATTACH; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages ATTACH PARTITION simulation.ridership_passages_2026_09 FOR VALUES FROM ('2026-09-01') TO ('2026-10-01');


--
-- Name: ridership_passages_2026_10; Type: TABLE ATTACH; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages ATTACH PARTITION simulation.ridership_passages_2026_10 FOR VALUES FROM ('2026-10-01') TO ('2026-11-01');


--
-- Name: ridership_passages_2026_11; Type: TABLE ATTACH; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages ATTACH PARTITION simulation.ridership_passages_2026_11 FOR VALUES FROM ('2026-11-01') TO ('2026-12-01');


--
-- Name: ridership_passages_2026_12; Type: TABLE ATTACH; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages ATTACH PARTITION simulation.ridership_passages_2026_12 FOR VALUES FROM ('2026-12-01') TO ('2027-01-01');


--
-- Name: venues venue_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.venues ALTER COLUMN venue_id SET DEFAULT nextval('public.venues_venue_id_seq'::regclass);


--
-- Name: astuce_impact_occurrences astuce_impact_occurrences_pkey; Type: CONSTRAINT; Schema: analytics; Owner: -
--

ALTER TABLE ONLY analytics.astuce_impact_occurrences
    ADD CONSTRAINT astuce_impact_occurrences_pkey PRIMARY KEY (run_id, event_uid, begin_ts);


--
-- Name: astuce_impact_runs astuce_impact_runs_pkey; Type: CONSTRAINT; Schema: analytics; Owner: -
--

ALTER TABLE ONLY analytics.astuce_impact_runs
    ADD CONSTRAINT astuce_impact_runs_pkey PRIMARY KEY (run_id);


--
-- Name: astuce_impact_runs astuce_impact_runs_result_sha256_key; Type: CONSTRAINT; Schema: analytics; Owner: -
--

ALTER TABLE ONLY analytics.astuce_impact_runs
    ADD CONSTRAINT astuce_impact_runs_result_sha256_key UNIQUE (result_sha256);


--
-- Name: counters counters_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.counters
    ADD CONSTRAINT counters_pkey PRIMARY KEY (counter_id);


--
-- Name: counts_hourly counts_hourly_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.counts_hourly
    ADD CONSTRAINT counts_hourly_pkey PRIMARY KEY (counter_id, ts);


--
-- Name: event_occurrences event_occurrences_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_occurrences
    ADD CONSTRAINT event_occurrences_pkey PRIMARY KEY (event_uid, begin_ts);


--
-- Name: event_zone event_zone_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_zone
    ADD CONSTRAINT event_zone_pkey PRIMARY KEY (venue_id, sensor_kind, sensor_id);


--
-- Name: events events_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.events
    ADD CONSTRAINT events_pkey PRIMARY KEY (event_uid);


--
-- Name: lovelo_stations lovelo_stations_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.lovelo_stations
    ADD CONSTRAINT lovelo_stations_pkey PRIMARY KEY (station_id);


--
-- Name: lovelo_status lovelo_status_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.lovelo_status
    ADD CONSTRAINT lovelo_status_pkey PRIMARY KEY (station_id, reported_at);


--
-- Name: venues venues_name_norm_city_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.venues
    ADD CONSTRAINT venues_name_norm_city_key UNIQUE (name_norm, city);


--
-- Name: venues venues_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.venues
    ADD CONSTRAINT venues_pkey PRIMARY KEY (venue_id);


--
-- Name: aggregation_archives aggregation_archives_pkey; Type: CONSTRAINT; Schema: realtime; Owner: -
--

ALTER TABLE ONLY realtime.aggregation_archives
    ADD CONSTRAINT aggregation_archives_pkey PRIMARY KEY (transformation_version, gtfs_version, source, sha256);


--
-- Name: collection_metadata collection_metadata_pkey; Type: CONSTRAINT; Schema: realtime; Owner: -
--

ALTER TABLE ONLY realtime.collection_metadata
    ADD CONSTRAINT collection_metadata_pkey PRIMARY KEY (transformation_version, gtfs_version, collection_id);


--
-- Name: hourly_metrics hourly_metrics_transformation_version_gtfs_version_source_h_key; Type: CONSTRAINT; Schema: realtime; Owner: -
--

ALTER TABLE ONLY realtime.hourly_metrics
    ADD CONSTRAINT hourly_metrics_transformation_version_gtfs_version_source_h_key UNIQUE NULLS NOT DISTINCT (transformation_version, gtfs_version, source, hour_utc, kind, mode_transport, route_id, stop_id);


--
-- Name: import_batches import_batches_pkey; Type: CONSTRAINT; Schema: realtime; Owner: -
--

ALTER TABLE ONLY realtime.import_batches
    ADD CONSTRAINT import_batches_pkey PRIMARY KEY (batch_id);


--
-- Name: service_alerts service_alerts_pkey; Type: CONSTRAINT; Schema: realtime; Owner: -
--

ALTER TABLE ONLY realtime.service_alerts
    ADD CONSTRAINT service_alerts_pkey PRIMARY KEY (transformation_version, gtfs_version, source, sha256, entity_index);


--
-- Name: stop_time_updates stop_time_updates_pkey; Type: CONSTRAINT; Schema: realtime; Owner: -
--

ALTER TABLE ONLY realtime.stop_time_updates
    ADD CONSTRAINT stop_time_updates_pkey PRIMARY KEY (transformation_version, gtfs_version, source, sha256, entity_index, stop_update_index);


--
-- Name: trip_updates trip_updates_pkey; Type: CONSTRAINT; Schema: realtime; Owner: -
--

ALTER TABLE ONLY realtime.trip_updates
    ADD CONSTRAINT trip_updates_pkey PRIMARY KEY (transformation_version, gtfs_version, source, sha256, entity_index);


--
-- Name: vehicle_positions vehicle_positions_pkey; Type: CONSTRAINT; Schema: realtime; Owner: -
--

ALTER TABLE ONLY realtime.vehicle_positions
    ADD CONSTRAINT vehicle_positions_pkey PRIMARY KEY (transformation_version, gtfs_version, source, sha256, entity_index);


--
-- Name: calendar_days calendar_days_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.calendar_days
    ADD CONSTRAINT calendar_days_pkey PRIMARY KEY (simulation_id, service_date);


--
-- Name: passage_templates passage_templates_dataset_id_trip_id_stop_sequence_key; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.passage_templates
    ADD CONSTRAINT passage_templates_dataset_id_trip_id_stop_sequence_key UNIQUE (dataset_id, trip_id, stop_sequence);


--
-- Name: passage_templates passage_templates_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.passage_templates
    ADD CONSTRAINT passage_templates_pkey PRIMARY KEY (dataset_id, template_id);


--
-- Name: ridership_datasets ridership_datasets_manifest_sha256_key; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_datasets
    ADD CONSTRAINT ridership_datasets_manifest_sha256_key UNIQUE (manifest_sha256);


--
-- Name: ridership_datasets ridership_datasets_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_datasets
    ADD CONSTRAINT ridership_datasets_pkey PRIMARY KEY (dataset_id);


--
-- Name: ridership_hourly ridership_hourly_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_hourly
    ADD CONSTRAINT ridership_hourly_pkey PRIMARY KEY (simulation_id, gtfs_version, service_date, service_id, route_id, direction_id, stop_id, service_hour);


--
-- Name: ridership_passages ridership_passages_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages
    ADD CONSTRAINT ridership_passages_pkey PRIMARY KEY (dataset_id, service_date, template_id);


--
-- Name: ridership_passages_2024_01 ridership_passages_2024_01_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages_2024_01
    ADD CONSTRAINT ridership_passages_2024_01_pkey PRIMARY KEY (dataset_id, service_date, template_id);


--
-- Name: ridership_passages_2024_02 ridership_passages_2024_02_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages_2024_02
    ADD CONSTRAINT ridership_passages_2024_02_pkey PRIMARY KEY (dataset_id, service_date, template_id);


--
-- Name: ridership_passages_2024_03 ridership_passages_2024_03_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages_2024_03
    ADD CONSTRAINT ridership_passages_2024_03_pkey PRIMARY KEY (dataset_id, service_date, template_id);


--
-- Name: ridership_passages_2024_04 ridership_passages_2024_04_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages_2024_04
    ADD CONSTRAINT ridership_passages_2024_04_pkey PRIMARY KEY (dataset_id, service_date, template_id);


--
-- Name: ridership_passages_2024_05 ridership_passages_2024_05_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages_2024_05
    ADD CONSTRAINT ridership_passages_2024_05_pkey PRIMARY KEY (dataset_id, service_date, template_id);


--
-- Name: ridership_passages_2024_06 ridership_passages_2024_06_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages_2024_06
    ADD CONSTRAINT ridership_passages_2024_06_pkey PRIMARY KEY (dataset_id, service_date, template_id);


--
-- Name: ridership_passages_2024_07 ridership_passages_2024_07_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages_2024_07
    ADD CONSTRAINT ridership_passages_2024_07_pkey PRIMARY KEY (dataset_id, service_date, template_id);


--
-- Name: ridership_passages_2024_08 ridership_passages_2024_08_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages_2024_08
    ADD CONSTRAINT ridership_passages_2024_08_pkey PRIMARY KEY (dataset_id, service_date, template_id);


--
-- Name: ridership_passages_2024_09 ridership_passages_2024_09_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages_2024_09
    ADD CONSTRAINT ridership_passages_2024_09_pkey PRIMARY KEY (dataset_id, service_date, template_id);


--
-- Name: ridership_passages_2024_10 ridership_passages_2024_10_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages_2024_10
    ADD CONSTRAINT ridership_passages_2024_10_pkey PRIMARY KEY (dataset_id, service_date, template_id);


--
-- Name: ridership_passages_2024_11 ridership_passages_2024_11_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages_2024_11
    ADD CONSTRAINT ridership_passages_2024_11_pkey PRIMARY KEY (dataset_id, service_date, template_id);


--
-- Name: ridership_passages_2024_12 ridership_passages_2024_12_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages_2024_12
    ADD CONSTRAINT ridership_passages_2024_12_pkey PRIMARY KEY (dataset_id, service_date, template_id);


--
-- Name: ridership_passages_2025_01 ridership_passages_2025_01_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages_2025_01
    ADD CONSTRAINT ridership_passages_2025_01_pkey PRIMARY KEY (dataset_id, service_date, template_id);


--
-- Name: ridership_passages_2025_02 ridership_passages_2025_02_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages_2025_02
    ADD CONSTRAINT ridership_passages_2025_02_pkey PRIMARY KEY (dataset_id, service_date, template_id);


--
-- Name: ridership_passages_2025_03 ridership_passages_2025_03_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages_2025_03
    ADD CONSTRAINT ridership_passages_2025_03_pkey PRIMARY KEY (dataset_id, service_date, template_id);


--
-- Name: ridership_passages_2025_04 ridership_passages_2025_04_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages_2025_04
    ADD CONSTRAINT ridership_passages_2025_04_pkey PRIMARY KEY (dataset_id, service_date, template_id);


--
-- Name: ridership_passages_2025_05 ridership_passages_2025_05_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages_2025_05
    ADD CONSTRAINT ridership_passages_2025_05_pkey PRIMARY KEY (dataset_id, service_date, template_id);


--
-- Name: ridership_passages_2025_06 ridership_passages_2025_06_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages_2025_06
    ADD CONSTRAINT ridership_passages_2025_06_pkey PRIMARY KEY (dataset_id, service_date, template_id);


--
-- Name: ridership_passages_2025_07 ridership_passages_2025_07_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages_2025_07
    ADD CONSTRAINT ridership_passages_2025_07_pkey PRIMARY KEY (dataset_id, service_date, template_id);


--
-- Name: ridership_passages_2025_08 ridership_passages_2025_08_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages_2025_08
    ADD CONSTRAINT ridership_passages_2025_08_pkey PRIMARY KEY (dataset_id, service_date, template_id);


--
-- Name: ridership_passages_2025_09 ridership_passages_2025_09_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages_2025_09
    ADD CONSTRAINT ridership_passages_2025_09_pkey PRIMARY KEY (dataset_id, service_date, template_id);


--
-- Name: ridership_passages_2025_10 ridership_passages_2025_10_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages_2025_10
    ADD CONSTRAINT ridership_passages_2025_10_pkey PRIMARY KEY (dataset_id, service_date, template_id);


--
-- Name: ridership_passages_2025_11 ridership_passages_2025_11_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages_2025_11
    ADD CONSTRAINT ridership_passages_2025_11_pkey PRIMARY KEY (dataset_id, service_date, template_id);


--
-- Name: ridership_passages_2025_12 ridership_passages_2025_12_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages_2025_12
    ADD CONSTRAINT ridership_passages_2025_12_pkey PRIMARY KEY (dataset_id, service_date, template_id);


--
-- Name: ridership_passages_2026_01 ridership_passages_2026_01_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages_2026_01
    ADD CONSTRAINT ridership_passages_2026_01_pkey PRIMARY KEY (dataset_id, service_date, template_id);


--
-- Name: ridership_passages_2026_02 ridership_passages_2026_02_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages_2026_02
    ADD CONSTRAINT ridership_passages_2026_02_pkey PRIMARY KEY (dataset_id, service_date, template_id);


--
-- Name: ridership_passages_2026_03 ridership_passages_2026_03_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages_2026_03
    ADD CONSTRAINT ridership_passages_2026_03_pkey PRIMARY KEY (dataset_id, service_date, template_id);


--
-- Name: ridership_passages_2026_04 ridership_passages_2026_04_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages_2026_04
    ADD CONSTRAINT ridership_passages_2026_04_pkey PRIMARY KEY (dataset_id, service_date, template_id);


--
-- Name: ridership_passages_2026_05 ridership_passages_2026_05_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages_2026_05
    ADD CONSTRAINT ridership_passages_2026_05_pkey PRIMARY KEY (dataset_id, service_date, template_id);


--
-- Name: ridership_passages_2026_06 ridership_passages_2026_06_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages_2026_06
    ADD CONSTRAINT ridership_passages_2026_06_pkey PRIMARY KEY (dataset_id, service_date, template_id);


--
-- Name: ridership_passages_2026_07 ridership_passages_2026_07_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages_2026_07
    ADD CONSTRAINT ridership_passages_2026_07_pkey PRIMARY KEY (dataset_id, service_date, template_id);


--
-- Name: ridership_passages_2026_08 ridership_passages_2026_08_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages_2026_08
    ADD CONSTRAINT ridership_passages_2026_08_pkey PRIMARY KEY (dataset_id, service_date, template_id);


--
-- Name: ridership_passages_2026_09 ridership_passages_2026_09_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages_2026_09
    ADD CONSTRAINT ridership_passages_2026_09_pkey PRIMARY KEY (dataset_id, service_date, template_id);


--
-- Name: ridership_passages_2026_10 ridership_passages_2026_10_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages_2026_10
    ADD CONSTRAINT ridership_passages_2026_10_pkey PRIMARY KEY (dataset_id, service_date, template_id);


--
-- Name: ridership_passages_2026_11 ridership_passages_2026_11_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages_2026_11
    ADD CONSTRAINT ridership_passages_2026_11_pkey PRIMARY KEY (dataset_id, service_date, template_id);


--
-- Name: ridership_passages_2026_12 ridership_passages_2026_12_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_passages_2026_12
    ADD CONSTRAINT ridership_passages_2026_12_pkey PRIMARY KEY (dataset_id, service_date, template_id);


--
-- Name: runs runs_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.runs
    ADD CONSTRAINT runs_pkey PRIMARY KEY (simulation_id);


--
-- Name: runs runs_simulation_id_gtfs_version_period_key; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.runs
    ADD CONSTRAINT runs_simulation_id_gtfs_version_period_key UNIQUE (simulation_id, gtfs_version, period);


--
-- Name: service_dates service_dates_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.service_dates
    ADD CONSTRAINT service_dates_pkey PRIMARY KEY (simulation_id, gtfs_version, service_date, service_id);


--
-- Name: vehicle_models vehicle_models_modele_vehicule_key; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.vehicle_models
    ADD CONSTRAINT vehicle_models_modele_vehicule_key UNIQUE (modele_vehicule);


--
-- Name: vehicle_models vehicle_models_modele_vehicule_mode_transport_capacite_vehi_key; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.vehicle_models
    ADD CONSTRAINT vehicle_models_modele_vehicule_mode_transport_capacite_vehi_key UNIQUE (modele_vehicule, mode_transport, capacite_vehicule);


--
-- Name: vehicle_models vehicle_models_pkey; Type: CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.vehicle_models
    ADD CONSTRAINT vehicle_models_pkey PRIMARY KEY (modele_id);


--
-- Name: agencies agencies_pkey; Type: CONSTRAINT; Schema: transport; Owner: -
--

ALTER TABLE ONLY transport.agencies
    ADD CONSTRAINT agencies_pkey PRIMARY KEY (gtfs_version, agency_id);


--
-- Name: feeds feeds_pkey; Type: CONSTRAINT; Schema: transport; Owner: -
--

ALTER TABLE ONLY transport.feeds
    ADD CONSTRAINT feeds_pkey PRIMARY KEY (gtfs_version);


--
-- Name: feeds feeds_source_sha256_key; Type: CONSTRAINT; Schema: transport; Owner: -
--

ALTER TABLE ONLY transport.feeds
    ADD CONSTRAINT feeds_source_sha256_key UNIQUE (source_sha256);


--
-- Name: line_calendar line_calendar_pkey; Type: CONSTRAINT; Schema: transport; Owner: -
--

ALTER TABLE ONLY transport.line_calendar
    ADD CONSTRAINT line_calendar_pkey PRIMARY KEY (gtfs_version, route_id, service_date);


--
-- Name: routes routes_pkey; Type: CONSTRAINT; Schema: transport; Owner: -
--

ALTER TABLE ONLY transport.routes
    ADD CONSTRAINT routes_pkey PRIMARY KEY (gtfs_version, route_id);


--
-- Name: service_dates service_dates_gtfs_version_service_id_service_date_is_activ_key; Type: CONSTRAINT; Schema: transport; Owner: -
--

ALTER TABLE ONLY transport.service_dates
    ADD CONSTRAINT service_dates_gtfs_version_service_id_service_date_is_activ_key UNIQUE (gtfs_version, service_id, service_date, is_active);


--
-- Name: service_dates service_dates_pkey; Type: CONSTRAINT; Schema: transport; Owner: -
--

ALTER TABLE ONLY transport.service_dates
    ADD CONSTRAINT service_dates_pkey PRIMARY KEY (gtfs_version, service_id, service_date);


--
-- Name: service_profiles service_profiles_pkey; Type: CONSTRAINT; Schema: transport; Owner: -
--

ALTER TABLE ONLY transport.service_profiles
    ADD CONSTRAINT service_profiles_pkey PRIMARY KEY (gtfs_version, service_id, route_id, direction_id, stop_id, service_hour);


--
-- Name: services services_pkey; Type: CONSTRAINT; Schema: transport; Owner: -
--

ALTER TABLE ONLY transport.services
    ADD CONSTRAINT services_pkey PRIMARY KEY (gtfs_version, service_id);


--
-- Name: shape_ids shape_ids_pkey; Type: CONSTRAINT; Schema: transport; Owner: -
--

ALTER TABLE ONLY transport.shape_ids
    ADD CONSTRAINT shape_ids_pkey PRIMARY KEY (gtfs_version, shape_id);


--
-- Name: shapes shapes_pkey; Type: CONSTRAINT; Schema: transport; Owner: -
--

ALTER TABLE ONLY transport.shapes
    ADD CONSTRAINT shapes_pkey PRIMARY KEY (gtfs_version, shape_id, shape_pt_sequence);


--
-- Name: stop_times stop_times_pkey; Type: CONSTRAINT; Schema: transport; Owner: -
--

ALTER TABLE ONLY transport.stop_times
    ADD CONSTRAINT stop_times_pkey PRIMARY KEY (gtfs_version, trip_id, stop_sequence);


--
-- Name: stops stops_gtfs_version_parent_id_key; Type: CONSTRAINT; Schema: transport; Owner: -
--

ALTER TABLE ONLY transport.stops
    ADD CONSTRAINT stops_gtfs_version_parent_id_key UNIQUE (gtfs_version, parent_id);


--
-- Name: stops stops_gtfs_version_platform_id_key; Type: CONSTRAINT; Schema: transport; Owner: -
--

ALTER TABLE ONLY transport.stops
    ADD CONSTRAINT stops_gtfs_version_platform_id_key UNIQUE (gtfs_version, platform_id);


--
-- Name: stops stops_gtfs_version_platform_id_station_id_key; Type: CONSTRAINT; Schema: transport; Owner: -
--

ALTER TABLE ONLY transport.stops
    ADD CONSTRAINT stops_gtfs_version_platform_id_station_id_key UNIQUE (gtfs_version, platform_id, station_id);


--
-- Name: stops stops_pkey; Type: CONSTRAINT; Schema: transport; Owner: -
--

ALTER TABLE ONLY transport.stops
    ADD CONSTRAINT stops_pkey PRIMARY KEY (gtfs_version, stop_id);


--
-- Name: transfers transfers_pkey; Type: CONSTRAINT; Schema: transport; Owner: -
--

ALTER TABLE ONLY transport.transfers
    ADD CONSTRAINT transfers_pkey PRIMARY KEY (gtfs_version, from_stop_id, to_stop_id);


--
-- Name: trips trips_pkey; Type: CONSTRAINT; Schema: transport; Owner: -
--

ALTER TABLE ONLY transport.trips
    ADD CONSTRAINT trips_pkey PRIMARY KEY (gtfs_version, trip_id);


--
-- Name: venue_stops venue_stops_pkey; Type: CONSTRAINT; Schema: transport; Owner: -
--

ALTER TABLE ONLY transport.venue_stops
    ADD CONSTRAINT venue_stops_pkey PRIMARY KEY (gtfs_version, venue_id, stop_id);


--
-- Name: mv_calendrier_cle; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX mv_calendrier_cle ON public.mv_calendrier USING btree (counter_id, ts);


--
-- Name: rt_collection_metadata_time_idx; Type: INDEX; Schema: realtime; Owner: -
--

CREATE INDEX rt_collection_metadata_time_idx ON realtime.collection_metadata USING btree (source, collected_at DESC);


--
-- Name: rt_hourly_metrics_hour_idx; Type: INDEX; Schema: realtime; Owner: -
--

CREATE INDEX rt_hourly_metrics_hour_idx ON realtime.hourly_metrics USING btree (hour_utc);


--
-- Name: rt_service_alerts_time_idx; Type: INDEX; Schema: realtime; Owner: -
--

CREATE INDEX rt_service_alerts_time_idx ON realtime.service_alerts USING btree (source, feed_timestamp DESC);


--
-- Name: rt_stop_time_updates_time_idx; Type: INDEX; Schema: realtime; Owner: -
--

CREATE INDEX rt_stop_time_updates_time_idx ON realtime.stop_time_updates USING btree (stop_id, feed_timestamp DESC);


--
-- Name: rt_trip_updates_time_idx; Type: INDEX; Schema: realtime; Owner: -
--

CREATE INDEX rt_trip_updates_time_idx ON realtime.trip_updates USING btree (source, feed_timestamp DESC);


--
-- Name: rt_vehicle_positions_time_idx; Type: INDEX; Schema: realtime; Owner: -
--

CREATE INDEX rt_vehicle_positions_time_idx ON realtime.vehicle_positions USING btree (source, feed_timestamp DESC);


--
-- Name: ridership_stop_ts_idx; Type: INDEX; Schema: simulation; Owner: -
--

CREATE INDEX ridership_stop_ts_idx ON simulation.ridership_hourly USING btree (simulation_id, stop_id, ts);


--
-- Name: profiles_stop_idx; Type: INDEX; Schema: transport; Owner: -
--

CREATE INDEX profiles_stop_idx ON transport.service_profiles USING btree (gtfs_version, stop_id, service_hour);


--
-- Name: service_dates_active_idx; Type: INDEX; Schema: transport; Owner: -
--

CREATE INDEX service_dates_active_idx ON transport.service_dates USING btree (gtfs_version, service_date, service_id) WHERE is_active;


--
-- Name: stop_times_stop_idx; Type: INDEX; Schema: transport; Owner: -
--

CREATE INDEX stop_times_stop_idx ON transport.stop_times USING btree (gtfs_version, stop_id, departure_seconds);


--
-- Name: stops_station_idx; Type: INDEX; Schema: transport; Owner: -
--

CREATE INDEX stops_station_idx ON transport.stops USING btree (gtfs_version, station_id);


--
-- Name: trips_route_service_idx; Type: INDEX; Schema: transport; Owner: -
--

CREATE INDEX trips_route_service_idx ON transport.trips USING btree (gtfs_version, route_id, service_id);


--
-- Name: venue_stops_distance_idx; Type: INDEX; Schema: transport; Owner: -
--

CREATE INDEX venue_stops_distance_idx ON transport.venue_stops USING btree (gtfs_version, venue_id, distance_m);


--
-- Name: ridership_passages_2024_01_pkey; Type: INDEX ATTACH; Schema: simulation; Owner: -
--

ALTER INDEX simulation.ridership_passages_pkey ATTACH PARTITION simulation.ridership_passages_2024_01_pkey;


--
-- Name: ridership_passages_2024_02_pkey; Type: INDEX ATTACH; Schema: simulation; Owner: -
--

ALTER INDEX simulation.ridership_passages_pkey ATTACH PARTITION simulation.ridership_passages_2024_02_pkey;


--
-- Name: ridership_passages_2024_03_pkey; Type: INDEX ATTACH; Schema: simulation; Owner: -
--

ALTER INDEX simulation.ridership_passages_pkey ATTACH PARTITION simulation.ridership_passages_2024_03_pkey;


--
-- Name: ridership_passages_2024_04_pkey; Type: INDEX ATTACH; Schema: simulation; Owner: -
--

ALTER INDEX simulation.ridership_passages_pkey ATTACH PARTITION simulation.ridership_passages_2024_04_pkey;


--
-- Name: ridership_passages_2024_05_pkey; Type: INDEX ATTACH; Schema: simulation; Owner: -
--

ALTER INDEX simulation.ridership_passages_pkey ATTACH PARTITION simulation.ridership_passages_2024_05_pkey;


--
-- Name: ridership_passages_2024_06_pkey; Type: INDEX ATTACH; Schema: simulation; Owner: -
--

ALTER INDEX simulation.ridership_passages_pkey ATTACH PARTITION simulation.ridership_passages_2024_06_pkey;


--
-- Name: ridership_passages_2024_07_pkey; Type: INDEX ATTACH; Schema: simulation; Owner: -
--

ALTER INDEX simulation.ridership_passages_pkey ATTACH PARTITION simulation.ridership_passages_2024_07_pkey;


--
-- Name: ridership_passages_2024_08_pkey; Type: INDEX ATTACH; Schema: simulation; Owner: -
--

ALTER INDEX simulation.ridership_passages_pkey ATTACH PARTITION simulation.ridership_passages_2024_08_pkey;


--
-- Name: ridership_passages_2024_09_pkey; Type: INDEX ATTACH; Schema: simulation; Owner: -
--

ALTER INDEX simulation.ridership_passages_pkey ATTACH PARTITION simulation.ridership_passages_2024_09_pkey;


--
-- Name: ridership_passages_2024_10_pkey; Type: INDEX ATTACH; Schema: simulation; Owner: -
--

ALTER INDEX simulation.ridership_passages_pkey ATTACH PARTITION simulation.ridership_passages_2024_10_pkey;


--
-- Name: ridership_passages_2024_11_pkey; Type: INDEX ATTACH; Schema: simulation; Owner: -
--

ALTER INDEX simulation.ridership_passages_pkey ATTACH PARTITION simulation.ridership_passages_2024_11_pkey;


--
-- Name: ridership_passages_2024_12_pkey; Type: INDEX ATTACH; Schema: simulation; Owner: -
--

ALTER INDEX simulation.ridership_passages_pkey ATTACH PARTITION simulation.ridership_passages_2024_12_pkey;


--
-- Name: ridership_passages_2025_01_pkey; Type: INDEX ATTACH; Schema: simulation; Owner: -
--

ALTER INDEX simulation.ridership_passages_pkey ATTACH PARTITION simulation.ridership_passages_2025_01_pkey;


--
-- Name: ridership_passages_2025_02_pkey; Type: INDEX ATTACH; Schema: simulation; Owner: -
--

ALTER INDEX simulation.ridership_passages_pkey ATTACH PARTITION simulation.ridership_passages_2025_02_pkey;


--
-- Name: ridership_passages_2025_03_pkey; Type: INDEX ATTACH; Schema: simulation; Owner: -
--

ALTER INDEX simulation.ridership_passages_pkey ATTACH PARTITION simulation.ridership_passages_2025_03_pkey;


--
-- Name: ridership_passages_2025_04_pkey; Type: INDEX ATTACH; Schema: simulation; Owner: -
--

ALTER INDEX simulation.ridership_passages_pkey ATTACH PARTITION simulation.ridership_passages_2025_04_pkey;


--
-- Name: ridership_passages_2025_05_pkey; Type: INDEX ATTACH; Schema: simulation; Owner: -
--

ALTER INDEX simulation.ridership_passages_pkey ATTACH PARTITION simulation.ridership_passages_2025_05_pkey;


--
-- Name: ridership_passages_2025_06_pkey; Type: INDEX ATTACH; Schema: simulation; Owner: -
--

ALTER INDEX simulation.ridership_passages_pkey ATTACH PARTITION simulation.ridership_passages_2025_06_pkey;


--
-- Name: ridership_passages_2025_07_pkey; Type: INDEX ATTACH; Schema: simulation; Owner: -
--

ALTER INDEX simulation.ridership_passages_pkey ATTACH PARTITION simulation.ridership_passages_2025_07_pkey;


--
-- Name: ridership_passages_2025_08_pkey; Type: INDEX ATTACH; Schema: simulation; Owner: -
--

ALTER INDEX simulation.ridership_passages_pkey ATTACH PARTITION simulation.ridership_passages_2025_08_pkey;


--
-- Name: ridership_passages_2025_09_pkey; Type: INDEX ATTACH; Schema: simulation; Owner: -
--

ALTER INDEX simulation.ridership_passages_pkey ATTACH PARTITION simulation.ridership_passages_2025_09_pkey;


--
-- Name: ridership_passages_2025_10_pkey; Type: INDEX ATTACH; Schema: simulation; Owner: -
--

ALTER INDEX simulation.ridership_passages_pkey ATTACH PARTITION simulation.ridership_passages_2025_10_pkey;


--
-- Name: ridership_passages_2025_11_pkey; Type: INDEX ATTACH; Schema: simulation; Owner: -
--

ALTER INDEX simulation.ridership_passages_pkey ATTACH PARTITION simulation.ridership_passages_2025_11_pkey;


--
-- Name: ridership_passages_2025_12_pkey; Type: INDEX ATTACH; Schema: simulation; Owner: -
--

ALTER INDEX simulation.ridership_passages_pkey ATTACH PARTITION simulation.ridership_passages_2025_12_pkey;


--
-- Name: ridership_passages_2026_01_pkey; Type: INDEX ATTACH; Schema: simulation; Owner: -
--

ALTER INDEX simulation.ridership_passages_pkey ATTACH PARTITION simulation.ridership_passages_2026_01_pkey;


--
-- Name: ridership_passages_2026_02_pkey; Type: INDEX ATTACH; Schema: simulation; Owner: -
--

ALTER INDEX simulation.ridership_passages_pkey ATTACH PARTITION simulation.ridership_passages_2026_02_pkey;


--
-- Name: ridership_passages_2026_03_pkey; Type: INDEX ATTACH; Schema: simulation; Owner: -
--

ALTER INDEX simulation.ridership_passages_pkey ATTACH PARTITION simulation.ridership_passages_2026_03_pkey;


--
-- Name: ridership_passages_2026_04_pkey; Type: INDEX ATTACH; Schema: simulation; Owner: -
--

ALTER INDEX simulation.ridership_passages_pkey ATTACH PARTITION simulation.ridership_passages_2026_04_pkey;


--
-- Name: ridership_passages_2026_05_pkey; Type: INDEX ATTACH; Schema: simulation; Owner: -
--

ALTER INDEX simulation.ridership_passages_pkey ATTACH PARTITION simulation.ridership_passages_2026_05_pkey;


--
-- Name: ridership_passages_2026_06_pkey; Type: INDEX ATTACH; Schema: simulation; Owner: -
--

ALTER INDEX simulation.ridership_passages_pkey ATTACH PARTITION simulation.ridership_passages_2026_06_pkey;


--
-- Name: ridership_passages_2026_07_pkey; Type: INDEX ATTACH; Schema: simulation; Owner: -
--

ALTER INDEX simulation.ridership_passages_pkey ATTACH PARTITION simulation.ridership_passages_2026_07_pkey;


--
-- Name: ridership_passages_2026_08_pkey; Type: INDEX ATTACH; Schema: simulation; Owner: -
--

ALTER INDEX simulation.ridership_passages_pkey ATTACH PARTITION simulation.ridership_passages_2026_08_pkey;


--
-- Name: ridership_passages_2026_09_pkey; Type: INDEX ATTACH; Schema: simulation; Owner: -
--

ALTER INDEX simulation.ridership_passages_pkey ATTACH PARTITION simulation.ridership_passages_2026_09_pkey;


--
-- Name: ridership_passages_2026_10_pkey; Type: INDEX ATTACH; Schema: simulation; Owner: -
--

ALTER INDEX simulation.ridership_passages_pkey ATTACH PARTITION simulation.ridership_passages_2026_10_pkey;


--
-- Name: ridership_passages_2026_11_pkey; Type: INDEX ATTACH; Schema: simulation; Owner: -
--

ALTER INDEX simulation.ridership_passages_pkey ATTACH PARTITION simulation.ridership_passages_2026_11_pkey;


--
-- Name: ridership_passages_2026_12_pkey; Type: INDEX ATTACH; Schema: simulation; Owner: -
--

ALTER INDEX simulation.ridership_passages_pkey ATTACH PARTITION simulation.ridership_passages_2026_12_pkey;


--
-- Name: astuce_impact_occurrences astuce_impact_occurrences_run_id_fkey; Type: FK CONSTRAINT; Schema: analytics; Owner: -
--

ALTER TABLE ONLY analytics.astuce_impact_occurrences
    ADD CONSTRAINT astuce_impact_occurrences_run_id_fkey FOREIGN KEY (run_id) REFERENCES analytics.astuce_impact_runs(run_id);


--
-- Name: astuce_impact_runs astuce_impact_runs_dataset_id_fkey; Type: FK CONSTRAINT; Schema: analytics; Owner: -
--

ALTER TABLE ONLY analytics.astuce_impact_runs
    ADD CONSTRAINT astuce_impact_runs_dataset_id_fkey FOREIGN KEY (dataset_id) REFERENCES simulation.ridership_datasets(dataset_id);


--
-- Name: astuce_impact_runs astuce_impact_runs_gtfs_version_fkey; Type: FK CONSTRAINT; Schema: analytics; Owner: -
--

ALTER TABLE ONLY analytics.astuce_impact_runs
    ADD CONSTRAINT astuce_impact_runs_gtfs_version_fkey FOREIGN KEY (gtfs_version) REFERENCES transport.feeds(gtfs_version);


--
-- Name: counts_hourly counts_hourly_counter_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.counts_hourly
    ADD CONSTRAINT counts_hourly_counter_id_fkey FOREIGN KEY (counter_id) REFERENCES public.counters(counter_id);


--
-- Name: event_occurrences event_occurrences_event_uid_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_occurrences
    ADD CONSTRAINT event_occurrences_event_uid_fkey FOREIGN KEY (event_uid) REFERENCES public.events(event_uid) ON DELETE CASCADE;


--
-- Name: event_zone event_zone_venue_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_zone
    ADD CONSTRAINT event_zone_venue_id_fkey FOREIGN KEY (venue_id) REFERENCES public.venues(venue_id);


--
-- Name: events events_venue_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.events
    ADD CONSTRAINT events_venue_id_fkey FOREIGN KEY (venue_id) REFERENCES public.venues(venue_id);


--
-- Name: lovelo_status lovelo_status_station_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.lovelo_status
    ADD CONSTRAINT lovelo_status_station_id_fkey FOREIGN KEY (station_id) REFERENCES public.lovelo_stations(station_id);


--
-- Name: aggregation_archives aggregation_archives_gtfs_version_fkey; Type: FK CONSTRAINT; Schema: realtime; Owner: -
--

ALTER TABLE ONLY realtime.aggregation_archives
    ADD CONSTRAINT aggregation_archives_gtfs_version_fkey FOREIGN KEY (gtfs_version) REFERENCES transport.feeds(gtfs_version);


--
-- Name: collection_metadata collection_metadata_gtfs_version_fkey; Type: FK CONSTRAINT; Schema: realtime; Owner: -
--

ALTER TABLE ONLY realtime.collection_metadata
    ADD CONSTRAINT collection_metadata_gtfs_version_fkey FOREIGN KEY (gtfs_version) REFERENCES transport.feeds(gtfs_version);


--
-- Name: hourly_metrics hourly_metrics_gtfs_version_fkey; Type: FK CONSTRAINT; Schema: realtime; Owner: -
--

ALTER TABLE ONLY realtime.hourly_metrics
    ADD CONSTRAINT hourly_metrics_gtfs_version_fkey FOREIGN KEY (gtfs_version) REFERENCES transport.feeds(gtfs_version);


--
-- Name: import_batches import_batches_gtfs_version_fkey; Type: FK CONSTRAINT; Schema: realtime; Owner: -
--

ALTER TABLE ONLY realtime.import_batches
    ADD CONSTRAINT import_batches_gtfs_version_fkey FOREIGN KEY (gtfs_version) REFERENCES transport.feeds(gtfs_version);


--
-- Name: service_alerts service_alerts_gtfs_version_fkey; Type: FK CONSTRAINT; Schema: realtime; Owner: -
--

ALTER TABLE ONLY realtime.service_alerts
    ADD CONSTRAINT service_alerts_gtfs_version_fkey FOREIGN KEY (gtfs_version) REFERENCES transport.feeds(gtfs_version);


--
-- Name: stop_time_updates stop_time_updates_gtfs_version_fkey; Type: FK CONSTRAINT; Schema: realtime; Owner: -
--

ALTER TABLE ONLY realtime.stop_time_updates
    ADD CONSTRAINT stop_time_updates_gtfs_version_fkey FOREIGN KEY (gtfs_version) REFERENCES transport.feeds(gtfs_version);


--
-- Name: trip_updates trip_updates_gtfs_version_fkey; Type: FK CONSTRAINT; Schema: realtime; Owner: -
--

ALTER TABLE ONLY realtime.trip_updates
    ADD CONSTRAINT trip_updates_gtfs_version_fkey FOREIGN KEY (gtfs_version) REFERENCES transport.feeds(gtfs_version);


--
-- Name: vehicle_positions vehicle_positions_gtfs_version_fkey; Type: FK CONSTRAINT; Schema: realtime; Owner: -
--

ALTER TABLE ONLY realtime.vehicle_positions
    ADD CONSTRAINT vehicle_positions_gtfs_version_fkey FOREIGN KEY (gtfs_version) REFERENCES transport.feeds(gtfs_version);


--
-- Name: calendar_days calendar_days_simulation_id_gtfs_version_period_fkey; Type: FK CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.calendar_days
    ADD CONSTRAINT calendar_days_simulation_id_gtfs_version_period_fkey FOREIGN KEY (simulation_id, gtfs_version, period) REFERENCES simulation.runs(simulation_id, gtfs_version, period);


--
-- Name: passage_templates passage_templates_dataset_id_fkey; Type: FK CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.passage_templates
    ADD CONSTRAINT passage_templates_dataset_id_fkey FOREIGN KEY (dataset_id) REFERENCES simulation.ridership_datasets(dataset_id);


--
-- Name: passage_templates passage_templates_gtfs_version_trip_id_stop_sequence_fkey; Type: FK CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.passage_templates
    ADD CONSTRAINT passage_templates_gtfs_version_trip_id_stop_sequence_fkey FOREIGN KEY (gtfs_version, trip_id, stop_sequence) REFERENCES transport.stop_times(gtfs_version, trip_id, stop_sequence);


--
-- Name: ridership_datasets ridership_datasets_simulation_id_gtfs_version_period_fkey; Type: FK CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_datasets
    ADD CONSTRAINT ridership_datasets_simulation_id_gtfs_version_period_fkey FOREIGN KEY (simulation_id, gtfs_version, period) REFERENCES simulation.runs(simulation_id, gtfs_version, period);


--
-- Name: ridership_hourly ridership_hourly_gtfs_version_service_id_route_id_directio_fkey; Type: FK CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_hourly
    ADD CONSTRAINT ridership_hourly_gtfs_version_service_id_route_id_directio_fkey FOREIGN KEY (gtfs_version, service_id, route_id, direction_id, stop_id, service_hour) REFERENCES transport.service_profiles(gtfs_version, service_id, route_id, direction_id, stop_id, service_hour);


--
-- Name: ridership_hourly ridership_hourly_simulation_id_gtfs_version_service_date_s_fkey; Type: FK CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.ridership_hourly
    ADD CONSTRAINT ridership_hourly_simulation_id_gtfs_version_service_date_s_fkey FOREIGN KEY (simulation_id, gtfs_version, service_date, service_id) REFERENCES simulation.service_dates(simulation_id, gtfs_version, service_date, service_id);


--
-- Name: ridership_passages ridership_passages_dataset_id_template_id_fkey; Type: FK CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE simulation.ridership_passages
    ADD CONSTRAINT ridership_passages_dataset_id_template_id_fkey FOREIGN KEY (dataset_id, template_id) REFERENCES simulation.passage_templates(dataset_id, template_id);


--
-- Name: ridership_passages ridership_passages_modele_id_fkey; Type: FK CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE simulation.ridership_passages
    ADD CONSTRAINT ridership_passages_modele_id_fkey FOREIGN KEY (modele_id) REFERENCES simulation.vehicle_models(modele_id);


--
-- Name: runs runs_gtfs_version_fkey; Type: FK CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.runs
    ADD CONSTRAINT runs_gtfs_version_fkey FOREIGN KEY (gtfs_version) REFERENCES transport.feeds(gtfs_version);


--
-- Name: service_dates service_dates_gtfs_version_service_id_source_service_date__fkey; Type: FK CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.service_dates
    ADD CONSTRAINT service_dates_gtfs_version_service_id_source_service_date__fkey FOREIGN KEY (gtfs_version, service_id, source_service_date, source_active) REFERENCES transport.service_dates(gtfs_version, service_id, service_date, is_active);


--
-- Name: service_dates service_dates_simulation_id_gtfs_version_period_fkey; Type: FK CONSTRAINT; Schema: simulation; Owner: -
--

ALTER TABLE ONLY simulation.service_dates
    ADD CONSTRAINT service_dates_simulation_id_gtfs_version_period_fkey FOREIGN KEY (simulation_id, gtfs_version, period) REFERENCES simulation.runs(simulation_id, gtfs_version, period);


--
-- Name: agencies agencies_gtfs_version_fkey; Type: FK CONSTRAINT; Schema: transport; Owner: -
--

ALTER TABLE ONLY transport.agencies
    ADD CONSTRAINT agencies_gtfs_version_fkey FOREIGN KEY (gtfs_version) REFERENCES transport.feeds(gtfs_version);


--
-- Name: line_calendar line_calendar_gtfs_version_route_id_fkey; Type: FK CONSTRAINT; Schema: transport; Owner: -
--

ALTER TABLE ONLY transport.line_calendar
    ADD CONSTRAINT line_calendar_gtfs_version_route_id_fkey FOREIGN KEY (gtfs_version, route_id) REFERENCES transport.routes(gtfs_version, route_id);


--
-- Name: routes routes_gtfs_version_agency_id_fkey; Type: FK CONSTRAINT; Schema: transport; Owner: -
--

ALTER TABLE ONLY transport.routes
    ADD CONSTRAINT routes_gtfs_version_agency_id_fkey FOREIGN KEY (gtfs_version, agency_id) REFERENCES transport.agencies(gtfs_version, agency_id);


--
-- Name: service_dates service_dates_gtfs_version_service_id_fkey; Type: FK CONSTRAINT; Schema: transport; Owner: -
--

ALTER TABLE ONLY transport.service_dates
    ADD CONSTRAINT service_dates_gtfs_version_service_id_fkey FOREIGN KEY (gtfs_version, service_id) REFERENCES transport.services(gtfs_version, service_id);


--
-- Name: service_profiles service_profiles_gtfs_version_route_id_fkey; Type: FK CONSTRAINT; Schema: transport; Owner: -
--

ALTER TABLE ONLY transport.service_profiles
    ADD CONSTRAINT service_profiles_gtfs_version_route_id_fkey FOREIGN KEY (gtfs_version, route_id) REFERENCES transport.routes(gtfs_version, route_id);


--
-- Name: service_profiles service_profiles_gtfs_version_service_id_fkey; Type: FK CONSTRAINT; Schema: transport; Owner: -
--

ALTER TABLE ONLY transport.service_profiles
    ADD CONSTRAINT service_profiles_gtfs_version_service_id_fkey FOREIGN KEY (gtfs_version, service_id) REFERENCES transport.services(gtfs_version, service_id);


--
-- Name: service_profiles service_profiles_gtfs_version_stop_id_station_id_fkey; Type: FK CONSTRAINT; Schema: transport; Owner: -
--

ALTER TABLE ONLY transport.service_profiles
    ADD CONSTRAINT service_profiles_gtfs_version_stop_id_station_id_fkey FOREIGN KEY (gtfs_version, stop_id, station_id) REFERENCES transport.stops(gtfs_version, platform_id, station_id);


--
-- Name: services services_gtfs_version_fkey; Type: FK CONSTRAINT; Schema: transport; Owner: -
--

ALTER TABLE ONLY transport.services
    ADD CONSTRAINT services_gtfs_version_fkey FOREIGN KEY (gtfs_version) REFERENCES transport.feeds(gtfs_version);


--
-- Name: shape_ids shape_ids_gtfs_version_fkey; Type: FK CONSTRAINT; Schema: transport; Owner: -
--

ALTER TABLE ONLY transport.shape_ids
    ADD CONSTRAINT shape_ids_gtfs_version_fkey FOREIGN KEY (gtfs_version) REFERENCES transport.feeds(gtfs_version);


--
-- Name: shapes shapes_gtfs_version_shape_id_fkey; Type: FK CONSTRAINT; Schema: transport; Owner: -
--

ALTER TABLE ONLY transport.shapes
    ADD CONSTRAINT shapes_gtfs_version_shape_id_fkey FOREIGN KEY (gtfs_version, shape_id) REFERENCES transport.shape_ids(gtfs_version, shape_id);


--
-- Name: stop_times stop_times_gtfs_version_stop_id_fkey; Type: FK CONSTRAINT; Schema: transport; Owner: -
--

ALTER TABLE ONLY transport.stop_times
    ADD CONSTRAINT stop_times_gtfs_version_stop_id_fkey FOREIGN KEY (gtfs_version, stop_id) REFERENCES transport.stops(gtfs_version, platform_id);


--
-- Name: stop_times stop_times_gtfs_version_trip_id_fkey; Type: FK CONSTRAINT; Schema: transport; Owner: -
--

ALTER TABLE ONLY transport.stop_times
    ADD CONSTRAINT stop_times_gtfs_version_trip_id_fkey FOREIGN KEY (gtfs_version, trip_id) REFERENCES transport.trips(gtfs_version, trip_id);


--
-- Name: stops stops_gtfs_version_fkey; Type: FK CONSTRAINT; Schema: transport; Owner: -
--

ALTER TABLE ONLY transport.stops
    ADD CONSTRAINT stops_gtfs_version_fkey FOREIGN KEY (gtfs_version) REFERENCES transport.feeds(gtfs_version);


--
-- Name: stops stops_gtfs_version_parent_station_fkey; Type: FK CONSTRAINT; Schema: transport; Owner: -
--

ALTER TABLE ONLY transport.stops
    ADD CONSTRAINT stops_gtfs_version_parent_station_fkey FOREIGN KEY (gtfs_version, parent_station) REFERENCES transport.stops(gtfs_version, parent_id) DEFERRABLE INITIALLY DEFERRED;


--
-- Name: transfers transfers_gtfs_version_from_stop_id_fkey; Type: FK CONSTRAINT; Schema: transport; Owner: -
--

ALTER TABLE ONLY transport.transfers
    ADD CONSTRAINT transfers_gtfs_version_from_stop_id_fkey FOREIGN KEY (gtfs_version, from_stop_id) REFERENCES transport.stops(gtfs_version, stop_id);


--
-- Name: transfers transfers_gtfs_version_to_stop_id_fkey; Type: FK CONSTRAINT; Schema: transport; Owner: -
--

ALTER TABLE ONLY transport.transfers
    ADD CONSTRAINT transfers_gtfs_version_to_stop_id_fkey FOREIGN KEY (gtfs_version, to_stop_id) REFERENCES transport.stops(gtfs_version, stop_id);


--
-- Name: trips trips_gtfs_version_route_id_fkey; Type: FK CONSTRAINT; Schema: transport; Owner: -
--

ALTER TABLE ONLY transport.trips
    ADD CONSTRAINT trips_gtfs_version_route_id_fkey FOREIGN KEY (gtfs_version, route_id) REFERENCES transport.routes(gtfs_version, route_id);


--
-- Name: trips trips_gtfs_version_service_id_fkey; Type: FK CONSTRAINT; Schema: transport; Owner: -
--

ALTER TABLE ONLY transport.trips
    ADD CONSTRAINT trips_gtfs_version_service_id_fkey FOREIGN KEY (gtfs_version, service_id) REFERENCES transport.services(gtfs_version, service_id);


--
-- Name: trips trips_gtfs_version_shape_id_fkey; Type: FK CONSTRAINT; Schema: transport; Owner: -
--

ALTER TABLE ONLY transport.trips
    ADD CONSTRAINT trips_gtfs_version_shape_id_fkey FOREIGN KEY (gtfs_version, shape_id) REFERENCES transport.shape_ids(gtfs_version, shape_id);


--
-- Name: venue_stops venue_stops_gtfs_version_stop_id_fkey; Type: FK CONSTRAINT; Schema: transport; Owner: -
--

ALTER TABLE ONLY transport.venue_stops
    ADD CONSTRAINT venue_stops_gtfs_version_stop_id_fkey FOREIGN KEY (gtfs_version, stop_id) REFERENCES transport.stops(gtfs_version, platform_id);


--
-- Name: venue_stops venue_stops_venue_id_fkey; Type: FK CONSTRAINT; Schema: transport; Owner: -
--

ALTER TABLE ONLY transport.venue_stops
    ADD CONSTRAINT venue_stops_venue_id_fkey FOREIGN KEY (venue_id) REFERENCES public.venues(venue_id);


--
-- PostgreSQL database dump complete
--

\unrestrict tSjEXgCcvGfbuGh83wsbcBzmAOjPiBdB7HyHdDm6k4xW4o22emhdwfU8JoSj7y6

