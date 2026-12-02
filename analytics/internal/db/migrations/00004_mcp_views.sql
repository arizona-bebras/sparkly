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

CREATE ROLE IF NOT EXISTS sparkly_mcp_read;
GRANT SELECT ON mcp_logs TO sparkly_mcp_read;
GRANT SELECT ON mcp_metrics TO sparkly_mcp_read;
GRANT SELECT ON mcp_boots TO sparkly_mcp_read;
GRANT SELECT ON mcp_crashes TO sparkly_mcp_read;

CREATE SETTINGS PROFILE IF NOT EXISTS sparkly_mcp_logs SETTINGS
    readonly = 1 CONST,
    max_execution_time = 2 CONST,
    timeout_before_checking_execution_speed = 0 CONST,
    max_rows_to_read = 1000000 CONST,
    max_bytes_to_read = 67108864 CONST,
    max_memory_usage = 134217728 CONST,
    max_result_rows = 51 CONST,
    max_result_bytes = 1048576 CONST,
    max_threads = 2 CONST,
    max_concurrent_queries_for_user = 4 CONST,
    read_overflow_mode = 'throw' CONST,
    result_overflow_mode = 'throw' CONST,
    timeout_overflow_mode = 'throw' CONST
TO sparkly_mcp_read;

-- +goose Down
-- The role and profile are server-wide; roll back this database's access only.
REVOKE SELECT ON mcp_crashes FROM sparkly_mcp_read;
REVOKE SELECT ON mcp_boots FROM sparkly_mcp_read;
REVOKE SELECT ON mcp_metrics FROM sparkly_mcp_read;
REVOKE SELECT ON mcp_logs FROM sparkly_mcp_read;

DROP VIEW IF EXISTS mcp_crashes;
DROP VIEW IF EXISTS mcp_boots;
DROP VIEW IF EXISTS mcp_metrics;
DROP VIEW IF EXISTS mcp_logs;
