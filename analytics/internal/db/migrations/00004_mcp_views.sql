-- +goose NO TRANSACTION
-- +goose Up
CREATE VIEW IF NOT EXISTS mcp_logs
DEFINER = CURRENT_USER SQL SECURITY DEFINER AS
SELECT park_id, device_id, batch_id, event_index, received_at,
       level, module, message, truncated,
       multiIf(isNull(defmt_raw_hex), 'plain',
               isNotNull(message), 'defmt_decoded',
               has(diagnostics, 'defmt frame: malformed data'), 'defmt_invalid',
               'defmt_unavailable') AS decode_status
FROM logs_deduplicated;

CREATE VIEW IF NOT EXISTS mcp_metrics
DEFINER = CURRENT_USER SQL SECURITY DEFINER AS
SELECT park_id, device_id, received_at, metric_id, kind, value, counter_delta
FROM metrics_deduplicated;

CREATE VIEW IF NOT EXISTS mcp_boots
DEFINER = CURRENT_USER SQL SECURITY DEFINER AS
SELECT park_id, device_id, batch_id, event_index, received_at,
       boot_id, build_id, reset_reason, firmware_version
FROM boots_deduplicated;

CREATE VIEW IF NOT EXISTS mcp_crashes
DEFINER = CURRENT_USER SQL SECURITY DEFINER AS
SELECT c.park_id AS park_id, c.device_id AS device_id, c.batch_id AS batch_id,
       c.event_index AS event_index, c.received_at AS received_at,
       c.boot_id AS boot_id, c.build_id AS build_id, c.reason AS reason,
       arraySlice(c.frames, 1, 24) AS frames, length(c.frames) > 24 AS frames_truncated
FROM crashes_deduplicated AS c;

-- +goose Down
DROP VIEW IF EXISTS mcp_crashes;
DROP VIEW IF EXISTS mcp_boots;
DROP VIEW IF EXISTS mcp_metrics;
DROP VIEW IF EXISTS mcp_logs;
