-- Runs once, when the database is first created. Money is always whole cents.

-- owned by the orders service
CREATE TABLE products (
    id serial PRIMARY KEY,
    name text NOT NULL,
    price_cents int NOT NULL CHECK (price_cents > 0)
);
CREATE TABLE orders (
    id bigserial PRIMARY KEY,
    customer_id int NOT NULL,
    total_cents int NOT NULL,
    status text NOT NULL CHECK (status IN ('pending', 'paid', 'declined', 'failed')),
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE order_lines (
    order_id bigint NOT NULL REFERENCES orders,
    product_id int NOT NULL REFERENCES products,
    quantity int NOT NULL CHECK (quantity > 0),
    price_cents int NOT NULL
);

-- owned by the payments service. One row per order, so a repeated request can't charge twice
CREATE TABLE payments (
    order_id bigint PRIMARY KEY,
    amount_cents int NOT NULL,
    status text NOT NULL CHECK (status IN ('paid', 'declined')),
    created_at timestamptz NOT NULL DEFAULT now()
);

-- A shop with a past: 50 products, 2,000 customers, 1,000,000 paid orders of one item each
INSERT INTO products (name, price_cents) SELECT 'Product ' || i, 500 + i * 137 % 9500 FROM generate_series(1, 50) i;
INSERT INTO orders (customer_id, total_cents, status, created_at)
    SELECT 1 + i % 2000, p.price_cents, 'paid', now() - (1000001 - i) * interval '10 seconds'
    FROM generate_series(1, 1000000) i JOIN products p ON p.id = 1 + i % 50 ORDER BY i;
INSERT INTO order_lines SELECT o.id, 1 + o.id % 50, 1, o.total_cents FROM orders o;
INSERT INTO payments SELECT id, total_cents, 'paid', created_at FROM orders;

CREATE INDEX orders_by_customer ON orders (customer_id, created_at DESC);   -- "my orders" depends on this
CREATE INDEX lines_by_order ON order_lines (order_id);
ANALYZE;
