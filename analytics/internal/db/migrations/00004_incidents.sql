-- +goose NO TRANSACTION
-- +goose Up
CREATE TABLE IF NOT EXISTS incidents (
    incident_id UUID,
    park_id UUID,
    issue_id UUID,
    fingerprint String,
    source LowCardinality(String),
    device_id UUID,
    boot_id Nullable(String),
    build_id Nullable(String),
    received_at DateTime64(9, 'UTC'),
    monotonic_us UInt64,
    severity LowCardinality(String),
    signature String,
    confidence Float32,
    crash_ref Tuple(batch_id UUID, event_index UInt64),
    log_refs Array(Tuple(batch_id UUID, event_index UInt64)),
    template Nullable(String),
    truncated Bool,
    symbols_missing Bool,
    attributes Map(String, String)
)
ENGINE = ReplacingMergeTree(received_at)
ORDER BY (park_id, issue_id, received_at, incident_id);

ALTER TABLE incidents MODIFY SETTING deduplicate_merge_projection_mode = 'drop';

ALTER TABLE incidents
    ADD PROJECTION by_device (
        SELECT * ORDER BY (park_id, device_id, received_at, incident_id)
    );
    
CREATE TABLE IF NOT EXISTS issue_fingerprints (
    park_id UUID,
    fingerprint String,
    issue_id UUID,
    signature String,
    first_seen DateTime64(9, 'UTC'),
    last_seen DateTime64(9, 'UTC')
)
ENGINE = ReplacingMergeTree(last_seen)
ORDER BY (park_id, fingerprint);

-- +goose Down
DROP TABLE IF EXISTS incidents;
DROP TABLE IF EXISTS issue_fingerprints;