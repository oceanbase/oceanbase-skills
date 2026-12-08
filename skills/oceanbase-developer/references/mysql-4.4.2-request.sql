-- Bind tenant number, start and exclusive end (epoch microseconds), database trace ID.
SELECT tenant_id, request_time, trace_id, sql_id, svr_ip, svr_port, plan_id,
       elapsed_time, execute_time, queue_time, return_rows, rpc_count,
       is_inner_sql, is_executor_rpc, is_hit_plan
FROM oceanbase.GV$OB_SQL_AUDIT
WHERE tenant_id = ? AND request_time >= ? AND request_time < ? AND trace_id = ?
ORDER BY request_time
LIMIT 32;


-- Bind tenant number, node, RPC port, SQL ID and plan ID from the selected row.
SELECT plan_id, first_load_time, last_active_time,
       UNIX_TIMESTAMP(first_load_time) * 1000000 AS first_load_us,
       UNIX_TIMESTAMP(last_active_time) * 1000000 AS last_active_us
FROM oceanbase.GV$OB_PLAN_CACHE_PLAN_STAT
WHERE tenant_id = ? AND svr_ip = ? AND svr_port = ? AND sql_id = ? AND plan_id = ?;

-- After the identity check above, bind tenant number, node, RPC port and plan ID.
SELECT plan_line_id, operator, name, `rows` AS estimated_rows
FROM oceanbase.GV$OB_PLAN_CACHE_PLAN_EXPLAIN
WHERE tenant_id = ? AND svr_ip = ? AND svr_port = ? AND plan_id = ?
ORDER BY plan_line_id
LIMIT 256;
