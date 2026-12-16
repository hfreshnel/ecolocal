-- Rights of the application role riveo_api. Create it in SQL (README), never through the Neon API: API roles
-- belong to neon_superuser and would inherit write access to every table. Replayable.
-- Pipeline tables: read only (D24). Riveo tables: read and write.
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'riveo_api') THEN
        GRANT USAGE ON SCHEMA public TO riveo_api;
        GRANT SELECT ON lovelo_stations, lovelo_status, bike_parkings, events, event_occurrences,
                        event_lovelo, event_parkings, rejects, pipeline_runs,
                        v_event_offre_velo, v_event_occupation_lovelo, v_rejets, v_lovelo_dernier_etat
              TO riveo_api;
        REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON lovelo_stations, lovelo_status, bike_parkings, events,
              event_occurrences, event_lovelo, event_parkings, rejects, pipeline_runs FROM riveo_api;
        GRANT SELECT, INSERT, UPDATE, DELETE ON zones, transit_stops, nfc_tags, users, passages,
              merchants, voucher_offers, vouchers, points_ledger TO riveo_api;
        GRANT USAGE, SELECT ON SEQUENCE points_ledger_entry_id_seq TO riveo_api;
        GRANT EXECUTE ON FUNCTION distance_m(float8, float8, float8, float8) TO riveo_api;
    END IF;
END $$;
