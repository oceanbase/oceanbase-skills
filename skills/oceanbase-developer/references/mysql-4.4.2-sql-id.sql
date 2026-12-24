-- Bind tenant number, start and exclusive end (epoch microseconds), SQL ID.
-- Use this bounded lookup when only the statement shape is known. Report every
-- plausible candidate within the window and identify what distinguishes the target.
SELECT tenant_id, request_time, trace_id, sql_id, svr_ip, svr_port, plan_id,
       elapsed_time, execute_time, queue_time, return_rows, rpc_count,
       is_inner_sql, is_executor_rpc, is_hit_plan
FROM oceanbase.GV$OB_SQL_AUDIT
WHERE tenant_id = ? AND request_time >= ? AND request_time < ? AND sql_id = ?
ORDER BY request_time
LIMIT 32;
