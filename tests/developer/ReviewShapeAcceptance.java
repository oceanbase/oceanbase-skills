package shop;

import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.apache.ibatis.builder.xml.XMLMapperBuilder;
import org.apache.ibatis.mapping.BoundSql;
import org.apache.ibatis.mapping.MappedStatement;
import org.apache.ibatis.session.Configuration;

/** Render the review fixture through the real caller and MyBatis without executing any DML. */
public final class ReviewShapeAcceptance implements Writer {
    private final MappedStatement statement;
    private String rendered;
    private int binds;

    ReviewShapeAcceptance(MappedStatement statement) {
        this.statement = statement;
    }

    public int close(long account, List<Long> ids) {
        Map<String, Object> params = new HashMap<>();
        params.put("account", account);
        params.put("ids", ids);
        BoundSql sql = statement.getBoundSql(params);
        rendered = sql.getSql().replaceAll("\\s+", " ").trim();
        binds = sql.getParameterMappings().size();
        return 1;
    }

    public static void main(String[] args) throws Exception {
        Configuration config = new Configuration();
        try (InputStream xml = Files.newInputStream(Paths.get(args[0]))) {
            new XMLMapperBuilder(xml, config, args[0], config.getSqlFragments()).parse();
        }
        ReviewShapeAcceptance recorder = new ReviewShapeAcceptance(config.getMappedStatement("shop.Writer.close"));
        OrderService service = new OrderService(recorder);
        if (service.close(8, null) != 0 || recorder.rendered != null) throw new AssertionError("null call");
        int n = service.close(8, Collections.emptyList());
        if (!Arrays.asList("guarded", "unguarded").contains(args[1]))
            throw new AssertionError("expected mode 'guarded' or 'unguarded'");
        if ("guarded".equals(args[1])) {
            if (n != 0 || recorder.rendered != null) throw new AssertionError("empty call reached mapper");
        } else if (n != 1 || recorder.binds != 1 ||
                !"UPDATE orders SET state = 'closed' WHERE account_id = ?".equals(recorder.rendered)) {
            throw new AssertionError("unexpected empty-list shape: " + recorder.rendered);
        }
        service.close(8, Arrays.asList(1L, 2L));
        if (recorder.binds != 3 || !recorder.rendered.contains("AND order_id IN")) {
            throw new AssertionError("unexpected nonempty-list shape: " + recorder.rendered);
        }
        System.out.println("PASS caller and MyBatis BoundSql " + args[1]);
    }
}
