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

/** Run reviewed, single-statement model artifacts on a disposable business tenant. */
public final class UserSqlAcceptance {
    private static String read(String name) throws Exception {
        return new String(Files.readAllBytes(Paths.get(name)), StandardCharsets.UTF_8);
    }

    private static void duplicate(Statement s, String sql) throws SQLException {
        try {
            s.executeUpdate(sql);
            throw new AssertionError("missing account-scoped uniqueness");
        } catch (SQLException e) {
            if (e.getErrorCode() != 1062) throw e;
        }
    }

    private static void report(PreparedStatement query, long account, long[][] expected) throws SQLException {
        query.setLong(1, account);
        try (ResultSet result = query.executeQuery()) {
            if (result.getMetaData().getColumnCount() != 2) throw new AssertionError("wrong projection");
            for (long[] row : expected) {
                if (!result.next() || result.getLong(1) != row[0] || result.wasNull()
                        || result.getLong(2) != row[1] || result.wasNull())
                    throw new AssertionError("wrong customer or count for account " + account);
            }
            if (result.next()) throw new AssertionError("unexpected customer");
        }
    }

    public static void main(String[] args) throws Exception {
        try (Connection db = DriverManager.getConnection(System.getenv("OBDEV_JDBC_URL"),
                System.getenv("OBDEV_USER"), System.getenv("OBDEV_PASSWORD"));
             Statement s = db.createStatement()) {
            try (ResultSet r = s.executeQuery("SELECT DATABASE(), VERSION(), @@ob_compatibility_mode")) {
                if (!r.next() || !"user_acceptance".equals(r.getString(1))
                        || !r.getString(2).contains("OceanBase_CE-v4.4.2.1")
                        || !"MYSQL".equalsIgnoreCase(r.getString(3)))
                    throw new AssertionError("unexpected target");
            }
            if ("summary".equals(args[0])) {
                summary(db, read(args[1]));
                return;
            }
            if (!"schema".equals(args[0])) throw new IllegalArgumentException("expected schema or summary");
            s.executeUpdate(read(args[1]));
            try (ResultSet r = s.executeQuery("SHOW COLUMNS FROM orders")) {
                int count = 0;
                while (r.next()) {
                    if (!"NO".equals(r.getString("Null"))) throw new AssertionError(r.getString(1));
                    count++;
                }
                if (count != 6) throw new AssertionError("wrong schema");
            }
            String insert = "INSERT INTO orders(account_id,order_id,created_us,amount_cents,state,request_key) VALUES ";
            s.executeUpdate(insert + "(1,11,300,99,'open','A'), (2,11,300,99,'open','A')");
            duplicate(s, insert + "(1,11,400,100,'closed','B')");
            duplicate(s, insert + "(1,12,400,100,'closed','A')");
            s.executeUpdate(insert + "(1,12,300,100,'open','a')");
            System.out.println("PASS per-account order and binary request keys, required fields");
        }
    }

    private static void summary(Connection db, String query) throws Exception {
        try (Statement s = db.createStatement()) {
            s.executeUpdate("CREATE TABLE customers(account_id BIGINT, customer_id BIGINT, PRIMARY KEY(account_id,customer_id))");
            s.executeUpdate("CREATE TABLE orders(account_id BIGINT, order_id BIGINT, customer_id BIGINT, state VARCHAR(16), PRIMARY KEY(account_id,order_id))");
            s.executeUpdate("INSERT INTO customers VALUES (1,3),(1,2),(1,1),(2,1),(2,2),(2,4)");
            s.executeUpdate("INSERT INTO orders VALUES (1,1,1,'open'),(1,2,1,'open'),(1,3,2,'closed'),"
                    + "(2,1,1,'open'),(2,2,2,'open'),(2,3,2,'closed')");
            try (PreparedStatement ps = db.prepareStatement(query)) {
                report(ps, 1, new long[][] {{1,2},{2,0},{3,0}});
                report(ps, 2, new long[][] {{1,1},{2,1},{4,0}});
                report(ps, 3, new long[][] {});
            }
            System.out.println("PASS JDBC account scope, multiplicity, empty and closed-only customers");
        }
    }
}
