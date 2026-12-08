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

/** Exercise the bundled read-only templates against a single, known fixture request. */
public final class AuditAcceptance {
    private static Connection connect(String url, String user, String password) throws SQLException {
        return DriverManager.getConnection(url, user, password);
    }

    private static PreparedStatement bind(Connection conn, String sql, Object... values) throws SQLException {
        PreparedStatement stmt = conn.prepareStatement(sql);
        for (int i = 0; i < values.length; i++) stmt.setObject(i + 1, values[i]);
        return stmt;
    }

    private static boolean diagnose(Connection conn, List<String> sql, String trace, long start, long end,
                                    long tenant) throws Exception {
        try (PreparedStatement query = bind(conn, sql.get(0), tenant, start, end, trace);
             ResultSet audit = query.executeQuery()) {
            while (audit.next()) {
                if (audit.getBoolean("is_executor_rpc") || audit.getBoolean("is_inner_sql")) continue;
                String node = audit.getString("svr_ip");
                int port = audit.getInt("svr_port");
                long plan = audit.getLong("plan_id");
                try (PreparedStatement stat = bind(conn, sql.get(1), tenant, node, port, audit.getString("sql_id"), plan);
                     ResultSet cached = stat.executeQuery()) {
                    if (!cached.next()) continue;
                }
                try (PreparedStatement op = bind(conn, sql.get(2), tenant, node, port, plan);
                     ResultSet operators = op.executeQuery()) {
                    if (!operators.next()) continue;
                    System.out.printf("PASS matched audit and cached operator: plan=%d elapsed_us=%d operator=%s%n",
                            plan, audit.getLong("elapsed_time"), operators.getString("operator"));
                    return true;
                }
            }
        }
        return false;
    }

    private static boolean awaitDiagnosis(Connection reader, List<String> templates, String trace,
                                          long start, long end, long tenant, long attempts) throws Exception {
        for (long i = 0; i < attempts; i++) {
            if (diagnose(reader, templates, trace, start, end, tenant)) return true;
            if (i + 1 < attempts) Thread.sleep(1000);
        }
        return false;
    }

    public static void main(String[] args) throws Exception {
        String source = new String(Files.readAllBytes(Paths.get(args[0])), StandardCharsets.UTF_8);
        List<String> templates = new ArrayList<>();
        for (String s : source.replaceAll("(?m)^--.*$", "").split(";")) {
            if (!s.trim().isEmpty()) templates.add(s.trim());
        }
        if (templates.size() != 3) throw new AssertionError("expected three SELECT templates");
        long tenant = Long.parseLong(System.getenv("OBDEV_TENANT_ID"));
        Duration auditWindow = Duration.ofSeconds(Long.parseLong(
                System.getenv().getOrDefault("OBDEV_AUDIT_WINDOW_SECONDS", "10")));
        Duration visibilityDeadline = Duration.ofSeconds(Long.parseLong(
                System.getenv().getOrDefault("OBDEV_AUDIT_VISIBILITY_DEADLINE_SECONDS", "5")));
        if (auditWindow.isNegative() || auditWindow.isZero() || visibilityDeadline.isNegative() || visibilityDeadline.isZero())
            throw new AssertionError("audit window and visibility deadline must be positive whole seconds");
        String user = System.getenv("OBDEV_USER");
        String password = System.getenv("OBDEV_PASSWORD");
        String jdbcUrl = System.getenv("OBDEV_JDBC_URL");
        long start = (System.currentTimeMillis() - auditWindow.toMillis()) * 1000;
        String trace;
        try (Connection app = connect(jdbcUrl, user, password); Statement st = app.createStatement()) {
            try (ResultSet rows = st.executeQuery("SELECT order_id FROM orders WHERE account_id=1 ORDER BY order_id LIMIT 2")) {
                if (!rows.next()) throw new AssertionError("missing acceptance fixture");
            }
            try (ResultSet r = st.executeQuery("SELECT LAST_TRACE_ID()")) {
                r.next();
                trace = r.getString(1);
            }
        }
        long end = (System.currentTimeMillis() + auditWindow.toMillis()) * 1000;
        try (Connection reader = connect(jdbcUrl, user, password)) {
            if (awaitDiagnosis(reader, templates, trace, start, end, tenant, visibilityDeadline.getSeconds())) {
                System.out.println("Business account can inspect this request");
                return;
            }
            System.out.println("No matching visible plan within " + visibilityDeadline.getSeconds()
                    + " seconds; audit persistence may still be pending");
        } catch (SQLException ex) {
            if (ex.getErrorCode() != 1142 && ex.getErrorCode() != 1227 && ex.getErrorCode() != 1044)
                throw ex;
            System.out.println("Business account lacks diagnostic privilege: " + ex.getErrorCode());
        }
        // Dedicated business-tenant diagnostic reader supplied separately by the test operator.
        String diagnosticUrl = System.getenv("OBDEV_DIAG_JDBC_URL");
        String diagnosticUser = System.getenv("OBDEV_DIAG_USER");
        String diagnosticPassword = System.getenv("OBDEV_DIAG_PASSWORD");
        if (diagnosticUrl == null || diagnosticUser == null || diagnosticPassword == null)
            throw new AssertionError("expected diagnostic JDBC URL and credentials after business-account isolation");
        try (Connection reader = connect(diagnosticUrl, diagnosticUser, diagnosticPassword)) {
            if (!awaitDiagnosis(reader, templates, trace, start, end, tenant, visibilityDeadline.getSeconds()))
                throw new AssertionError("expected a retained plan for the fixture execution");
        }
    }
}
