package shop;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface Orders {
    List<OrderRow> list(@Param("account") long account, @Param("state") String state,
                        @Param("cursor") Cursor cursor, @Param("limit") int limit);

    final class OrderRow {
        public long orderId;
        public long createdUs;
    }

    final class Cursor {
        public final long account;
        public final String state;
        public final long createdUs;
        public final long orderId;

        public Cursor(long account, String state, OrderRow last) {
            this.account = account;
            this.state = state;
            this.createdUs = last.createdUs;
            this.orderId = last.orderId;
        }
    }
}
