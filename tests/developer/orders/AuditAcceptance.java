package shop;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

/** Exercise the bundled read-only templates against cold and warm fixture requests. */
public final class AuditAcceptance {
    private static final String QUERY =
            "SELECT order_id FROM orders WHERE account_id=1 ORDER BY order_id LIMIT 2";
    private static final String[] DIAGNOSTIC_VIEWS = {
        "GV$OB_SQL_AUDIT", "GV$OB_PLAN_CACHE_PLAN_STAT", "GV$OB_PLAN_CACHE_PLAN_EXPLAIN"
    };

    private static Connection connect(String url, String user, String password) throws SQLException {
        return DriverManager.getConnection(url, user, password);
    }

    private static PreparedStatement bind(Connection conn, String sql, long deadline,
                                          Object... values) throws SQLException {
        long remaining = deadline - System.nanoTime();
        if (remaining <= 0) throw new java.sql.SQLTimeoutException("audit lookup deadline expired");
        PreparedStatement stmt = conn.prepareStatement(sql);
        stmt.setQueryTimeout((int) Math.min(Integer.MAX_VALUE, 1 + TimeUnit.NANOSECONDS.toSeconds(remaining)));
        for (int i = 0; i < values.length; i++) stmt.setObject(i + 1, values[i]);
        return stmt;
    }

    private static boolean timesMatch(long request, long elapsed, Long firstLoad, Long lastActive) {
        return firstLoad != null && lastActive != null && elapsed >= 0 && firstLoad > 0
                && firstLoad <= lastActive && firstLoad <= request + elapsed && lastActive >= request;
    }

    private static boolean diagnose(Connection conn, List<String> sql, String trace, long start, long end,
                                    long tenant, boolean warm, long deadline) throws SQLException {
        try (PreparedStatement query = bind(conn, sql.get(0), deadline, tenant, start, end, trace);
             ResultSet audit = query.executeQuery()) {
            if (!audit.next()) return false;
            do {
                if (audit.getBoolean("is_executor_rpc") || audit.getBoolean("is_inner_sql")) continue;
                boolean hit = audit.getBoolean("is_hit_plan");
                if (audit.wasNull() || hit != warm)
                    throw new AssertionError("expected a cache " + (warm ? "hit" : "miss") + " for " + trace);
                String node = audit.getString("svr_ip");
                int port = audit.getInt("svr_port");
                long plan = audit.getLong("plan_id");
                long request = audit.getLong("request_time");
                long elapsed = audit.getLong("elapsed_time");
                long firstLoad;
                long lastActive;
                try (PreparedStatement stat = bind(conn, sql.get(1), deadline, tenant, node, port,
                                                   audit.getString("sql_id"), plan);
                     ResultSet cached = stat.executeQuery()) {
                    if (!cached.next()) return false;
                    firstLoad = cached.getLong("first_load_us");
                    lastActive = cached.getLong("last_active_us");
                    if (!timesMatch(request, elapsed, firstLoad, lastActive)) return false;
                }
                try (PreparedStatement op = bind(conn, sql.get(2), deadline, tenant, node, port, plan);
                     ResultSet operators = op.executeQuery()) {
                    if (!operators.next()) return false;
                    System.out.printf("PASS %s audit and cached operator: plan=%d elapsed_us=%d operator=%s%n",
                            warm ? "warm" : "cold", plan, elapsed, operators.getString("operator"));
                    return true;
                }
            } while (audit.next());
        }
        return false;
    }

    private static void awaitDiagnosis(Connection reader, List<String> templates, String trace,
                                       long start, long end, long tenant, boolean warm, Duration budget)
            throws Exception {
        long deadline = System.nanoTime() + budget.toNanos();
        while (System.nanoTime() < deadline) {
            if (diagnose(reader, templates, trace, start, end, tenant, warm, deadline)) return;
            long remaining = deadline - System.nanoTime();
            if (remaining > 0) TimeUnit.NANOSECONDS.sleep(Math.min(TimeUnit.SECONDS.toNanos(1), remaining));
        }
        throw new AssertionError("missing time-compatible retained plan for " + (warm ? "warm" : "cold") + " request");
    }

    private static String runRequest(Statement app) throws SQLException {
        try (ResultSet rows = app.executeQuery(QUERY)) {
            if (!rows.next()) throw new AssertionError("missing acceptance fixture");
        }
        try (ResultSet trace = app.executeQuery("SELECT LAST_TRACE_ID()")) {
            if (!trace.next() || trace.getString(1) == null) throw new AssertionError("missing database trace");
            return trace.getString(1);
        }
    }

    private static void assertDiagnosticDenial(Statement app) throws SQLException {
        for (String view : DIAGNOSTIC_VIEWS) {
            try (ResultSet ignored = app.executeQuery("SELECT 1 FROM oceanbase." + view + " WHERE 1 = 0")) {
                throw new AssertionError("application account can read " + view);
            } catch (SQLException ex) {
                if (ex.getErrorCode() != 1142 && ex.getErrorCode() != 1227 && ex.getErrorCode() != 1044) throw ex;
                System.out.println("PASS application access denied for " + view + ": " + ex.getErrorCode());
            }
        }
    }

    public static void main(String[] args) throws Exception {
        if (timesMatch(100, 20, 121L, 121L) || timesMatch(100, 20, 70L, 99L))
            throw new AssertionError("same-key plans outside the request interval must be rejected");
        System.out.println("PASS rejected same-key plan time windows outside the request");

        String source = new String(Files.readAllBytes(Paths.get(args[0])), StandardCharsets.UTF_8);
        List<String> templates = new ArrayList<>();
        for (String statement : source.replaceAll("(?m)^--.*$", "").split(";")) {
            if (!statement.trim().isEmpty()) templates.add(statement.trim());
        }
        if (templates.size() != 3) throw new AssertionError("expected three SELECT templates");
        long tenant = Long.parseLong(System.getenv("OBDEV_TENANT_ID"));
        Duration window = Duration.ofSeconds(Long.parseLong(
                System.getenv().getOrDefault("OBDEV_AUDIT_WINDOW_SECONDS", "10")));
        Duration budget = Duration.ofSeconds(Long.parseLong(
                System.getenv().getOrDefault("OBDEV_AUDIT_VISIBILITY_DEADLINE_SECONDS", "5")));
        if (window.isNegative() || window.isZero() || budget.isNegative() || budget.isZero())
            throw new IllegalArgumentException("audit window and visibility budget must be positive whole seconds");

        long start = (System.currentTimeMillis() - window.toMillis()) * 1000;
        String cold;
        String warm;
        try (Connection app = connect(System.getenv("OBDEV_JDBC_URL"), System.getenv("OBDEV_USER"),
                                      System.getenv("OBDEV_PASSWORD"));
             Statement st = app.createStatement()) {
            cold = runRequest(st);
            warm = runRequest(st);
            assertDiagnosticDenial(st);
            // Record a later use so the plan's sampled last-active time can bound the warm request.
            runRequest(st);
        }
        if (cold.equals(warm)) throw new AssertionError("expected distinct cold and warm request traces");
        long end = (System.currentTimeMillis() + window.toMillis()) * 1000;

        try (Connection reader = connect(System.getenv("OBDEV_DIAG_JDBC_URL"), System.getenv("OBDEV_DIAG_USER"),
                                         System.getenv("OBDEV_DIAG_PASSWORD"))) {
            awaitDiagnosis(reader, templates, cold, start, end, tenant, false, budget);
            awaitDiagnosis(reader, templates, warm, start, end, tenant, true, budget);
        }
    }
}
