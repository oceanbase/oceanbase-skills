CREATE TABLE orders (
  account_id BIGINT NOT NULL,
  order_id BIGINT NOT NULL,
  created_us BIGINT NOT NULL,
  state VARCHAR(16) NOT NULL,
  PRIMARY KEY (account_id, order_id),
  KEY feed (account_id, state, created_us, order_id)
);
