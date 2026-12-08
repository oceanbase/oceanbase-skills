package shop;

import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.Statement;
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;
import org.apache.ibatis.builder.xml.XMLMapperBuilder;
import org.apache.ibatis.datasource.unpooled.UnpooledDataSource;
import org.apache.ibatis.mapping.Environment;
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;
import org.apache.ibatis.transaction.jdbc.JdbcTransactionFactory;

public final class MapperAcceptance {
    private static void ids(List<Orders.OrderRow> rows, Long... expected) {
        List<Long> actual = rows.stream().map(r -> r.orderId).collect(Collectors.toList());
        if (!actual.equals(Arrays.asList(expected))) throw new AssertionError(actual);
    }

    private static void put(Connection connection, long account, long order, long time, String state) throws Exception {
        try (PreparedStatement st = connection.prepareStatement("INSERT INTO orders VALUES (?, ?, ?, ?)")) {
            st.setLong(1, account);
            st.setLong(2, order);
            st.setLong(3, time);
            st.setString(4, state);
            st.executeUpdate();
        }
    }

    private static void rejectScope(OrderFeed feed, long account, String state, Orders.Cursor cursor) {
        try {
            feed.page(account, state, cursor, 2);
            throw new AssertionError("accepted cursor with other scope");
        } catch (IllegalArgumentException expected) { }
    }

    public static void main(String[] args) throws Exception {
        UnpooledDataSource ds = new UnpooledDataSource("com.mysql.cj.jdbc.Driver",
                System.getenv("OBDEV_JDBC_URL"), System.getenv("OBDEV_USER"), System.getenv("OBDEV_PASSWORD"));
        Configuration conf = new Configuration(new Environment("acceptance", new JdbcTransactionFactory(), ds));
        try (InputStream xml = Files.newInputStream(Paths.get(args[0]))) {
            new XMLMapperBuilder(xml, conf, args[0], conf.getSqlFragments()).parse();
        }
        SqlSessionFactory sessions = new SqlSessionFactoryBuilder().build(conf);
        try (Connection writer = ds.getConnection();
             SqlSession session = sessions.openSession(true)) {
            try (Statement statement = writer.createStatement();
                 ResultSet identity = statement.executeQuery("SELECT CURRENT_USER(), VERSION(), DATABASE()")) {
                identity.next();
                if (!identity.getString(1).startsWith("feed_app@") || !"feed_acceptance".equals(identity.getString(3)))
                    throw new AssertionError("expected dedicated application principal and database");
                System.out.println("Application session " + identity.getString(1) + " on " + identity.getString(2));
            }
            try (Statement clear = writer.createStatement()) {
                try (ResultSet existing = clear.executeQuery("SELECT 1 FROM orders LIMIT 1")) {
                    if (existing.next()) throw new AssertionError("expected an empty acceptance fixture");
                }
            }
            writer.setAutoCommit(false);
            put(writer, 1, 10, 300, "open");
            put(writer, 1, 9, 300, "open");
            put(writer, 1, 8, 300, "open");
            put(writer, 1, 7, 200, "open");
            put(writer, 2, 10, 500, "open");
            put(writer, 2, 20, 500, "open");
            put(writer, 1, 11, 700, "closed");
            put(writer, 2, 6, 300, "open");
            put(writer, 1, 5, 300, "closed");
            writer.commit();
            OrderFeed feed = new OrderFeed(session.getMapper(Orders.class));
            List<Orders.OrderRow> first = feed.page(1, "open", null, 2);
            ids(first, 10L, 9L);
            Orders.Cursor cursor = new Orders.Cursor(1, "open", first.get(1));
            if (cursor.createdUs != 300) throw new AssertionError("timestamp mapping changed");
            put(writer, 1, 12, 600, "open");
            writer.commit();
            try (SqlSession fresh = sessions.openSession(true)) {
                ids(new OrderFeed(fresh.getMapper(Orders.class)).page(1, "open", null, 2), 12L, 10L);
            }
            List<Orders.OrderRow> next = feed.page(1, "open", cursor, 2);
            ids(next, 8L, 7L);
            ids(feed.page(1, "open", new Orders.Cursor(1, "open", next.get(1)), 2));
            ids(feed.page(2, "open", null, 2), 20L, 10L);
            ids(feed.page(1, "closed", null, 2), 11L);
            rejectScope(feed, 2, "open", cursor);
            rejectScope(feed, 1, "closed", cursor);
            System.out.println("PASS tied keys, result mapping, concurrent insert, terminal page, account and filter isolation");
        }
    }
}
