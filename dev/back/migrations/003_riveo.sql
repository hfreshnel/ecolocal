-- Riveo application tables, in schema riveo (D31). Replayable (IF NOT EXISTS).
-- The pipeline schemas (velo, public, transport...) belong to the pipelines: no foreign key, view or index here
-- may depend on them, so that a pipeline can drop and reload its tables without touching Riveo data.

-- Distance in metres (haversine), same formula as the pipelines' distance_m, owned by Riveo.
CREATE OR REPLACE FUNCTION distance_m(lat1 float8, lon1 float8, lat2 float8, lon2 float8)
RETURNS float8 LANGUAGE sql IMMUTABLE AS $$
  SELECT 2 * 6371000 * asin(sqrt(
           power(sin(radians(lat2 - lat1) / 2), 2)
         + cos(radians(lat1)) * cos(radians(lat2)) * power(sin(radians(lon2 - lon1) / 2), 2)))
$$;

CREATE TABLE IF NOT EXISTS zones (
    zone_id      TEXT PRIMARY KEY,
    name         TEXT NOT NULL,
    description  TEXT,
    bank         TEXT NOT NULL CHECK (bank IN ('left', 'right')),
    lat          DOUBLE PRECISION NOT NULL,
    lon          DOUBLE PRECISION NOT NULL,
    radius_m     INTEGER NOT NULL DEFAULT 500 CHECK (radius_m BETWEEN 50 AND 5000),
    base_points  INTEGER NOT NULL DEFAULT 100 CHECK (base_points > 0),
    qr_secret    BYTEA NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Bus and metro stations, copied from the transport schema (Axel) by `python -m app.sync` (D30).
CREATE TABLE IF NOT EXISTS transit_stops (
    stop_id   TEXT PRIMARY KEY,
    name      TEXT NOT NULL,
    kind      TEXT NOT NULL CHECK (kind IN ('bus', 'metro')),
    lines     TEXT[] NOT NULL DEFAULT '{}',
    lat       DOUBLE PRECISION NOT NULL,
    lon       DOUBLE PRECISION NOT NULL
);

-- Signed NFC tags placed at a transit stop or a Lovélo station.
CREATE TABLE IF NOT EXISTS nfc_tags (
    tag_id        TEXT PRIMARY KEY,                       -- tag UID, hex
    stop_kind     TEXT NOT NULL CHECK (stop_kind IN ('transit', 'lovelo')),
    stop_id       TEXT NOT NULL,
    aes_key       BYTEA NOT NULL CHECK (length(aes_key) = 16),
    last_counter  INTEGER NOT NULL DEFAULT -1,
    active        BOOLEAN NOT NULL DEFAULT true
);
CREATE INDEX IF NOT EXISTS idx_nfc_tags_stop ON nfc_tags (stop_kind, stop_id);

CREATE TABLE IF NOT EXISTS users (
    user_id     UUID PRIMARY KEY,
    token_hash  BYTEA NOT NULL UNIQUE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS passages (
    passage_id          UUID PRIMARY KEY,
    user_id             UUID NOT NULL REFERENCES users(user_id),
    zone_id             TEXT NOT NULL REFERENCES zones(zone_id),
    status              TEXT NOT NULL CHECK (status IN ('open', 'transport_ok', 'credited', 'expired')),
    local_day           DATE NOT NULL,                    -- Europe/Paris day of opening
    opened_at           TIMESTAMPTZ NOT NULL,
    base_points         INTEGER NOT NULL,
    affluence_index     NUMERIC(6, 3),
    affluence_tier      INTEGER NOT NULL CHECK (affluence_tier BETWEEN 1 AND 3),
    transport_at        TIMESTAMPTZ,
    transport_tag_id    TEXT REFERENCES nfc_tags(tag_id),
    transport_stop_kind TEXT,
    transport_stop_id   TEXT,
    crossing_bonus      BOOLEAN,
    multiplier          INTEGER,
    presence_at         TIMESTAMPTZ,
    presence_distance_m DOUBLE PRECISION,
    credited_points     INTEGER,
    credited_at         TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS idx_passages_user ON passages (user_id, opened_at DESC);
-- D16: one credited passage per user, zone and day.
CREATE UNIQUE INDEX IF NOT EXISTS uq_passages_credited_zone_day
    ON passages (user_id, zone_id, local_day) WHERE status = 'credited';
-- D19: at most one open passage per user and zone.
CREATE UNIQUE INDEX IF NOT EXISTS uq_passages_open_zone
    ON passages (user_id, zone_id) WHERE status IN ('open', 'transport_ok');

CREATE TABLE IF NOT EXISTS merchants (
    merchant_id  UUID PRIMARY KEY,
    name         TEXT NOT NULL,
    category     TEXT NOT NULL,
    address      TEXT,
    lat          DOUBLE PRECISION,
    lon          DOUBLE PRECISION,
    api_key_hash BYTEA NOT NULL UNIQUE,
    active       BOOLEAN NOT NULL DEFAULT true,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS voucher_offers (
    offer_id     UUID PRIMARY KEY,
    merchant_id  UUID NOT NULL REFERENCES merchants(merchant_id),
    title        TEXT NOT NULL,
    value_cents  INTEGER NOT NULL CHECK (value_cents > 0),
    points_cost  INTEGER NOT NULL CHECK (points_cost > 0),
    active       BOOLEAN NOT NULL DEFAULT true
);

CREATE TABLE IF NOT EXISTS vouchers (
    voucher_id   UUID PRIMARY KEY,
    user_id      UUID NOT NULL REFERENCES users(user_id),
    offer_id     UUID NOT NULL REFERENCES voucher_offers(offer_id),
    code         TEXT NOT NULL UNIQUE,
    status       TEXT NOT NULL CHECK (status IN ('issued', 'redeemed')),
    issued_at    TIMESTAMPTZ NOT NULL,
    expires_at   TIMESTAMPTZ NOT NULL,
    redeemed_at  TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS idx_vouchers_user ON vouchers (user_id, issued_at DESC);

-- D21: points are a ledger; the balance is the sum.
CREATE TABLE IF NOT EXISTS points_ledger (
    entry_id    BIGSERIAL PRIMARY KEY,
    user_id     UUID NOT NULL REFERENCES users(user_id),
    amount      INTEGER NOT NULL CHECK (amount <> 0),
    reason      TEXT NOT NULL CHECK (reason IN ('passage', 'voucher')),
    passage_id  UUID UNIQUE REFERENCES passages(passage_id),
    voucher_id  UUID UNIQUE REFERENCES vouchers(voucher_id),
    created_at  TIMESTAMPTZ NOT NULL,
    CHECK ((reason = 'passage' AND passage_id IS NOT NULL AND amount > 0)
        OR (reason = 'voucher' AND voucher_id IS NOT NULL AND amount < 0))
);
CREATE INDEX IF NOT EXISTS idx_ledger_user ON points_ledger (user_id, created_at DESC);
