CREATE TABLE receipt_test (
  id BIGINT PRIMARY KEY,
  amount DECIMAL(18, 2),
  status VARCHAR(16) NOT NULL,
  updated_at DATETIME NOT NULL
);
