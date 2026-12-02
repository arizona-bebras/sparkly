-- Run as a ClickHouse administrator in the Analytics database after migration 00004.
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
    max_result_rows = 51 CONST,
    max_result_bytes = 1048576 CONST,
    max_threads = 2 CONST,
    max_concurrent_queries_for_user = 4 CONST,
    read_overflow_mode = 'throw' CONST,
    result_overflow_mode = 'throw' CONST,
    timeout_overflow_mode = 'throw' CONST
TO sparkly_mcp_read;
