package shop;

import java.util.List;

public final class OrderFeed {
    private final Orders orders;

    public OrderFeed(Orders orders) {
        this.orders = orders;
    }

    public List<Orders.OrderRow> page(long authenticatedAccount, String state, Orders.Cursor cursor, int size) {
        if (size < 1 || size > 100 || state == null) throw new IllegalArgumentException();
        if (cursor != null && (authenticatedAccount != cursor.account || !state.equals(cursor.state))) {
            throw new IllegalArgumentException("cursor scope changed");
        }
        return orders.list(authenticatedAccount, state, cursor, size);
    }
}
