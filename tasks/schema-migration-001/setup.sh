#!/bin/bash
# Create orders table with seed data (pre-migration state).

psql <<'SQL'
CREATE TABLE IF NOT EXISTS public.orders (
    order_id SERIAL PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT now()
);

-- Insert 500 orders
INSERT INTO public.orders (customer_id, total_amount, created_at)
SELECT
    (random() * 100 + 1)::int,
    (random() * 500 + 10)::numeric(12,2),
    '2024-01-01'::timestamp + (random() * 180)::int * interval '1 day'
FROM generate_series(1, 500);
SQL

echo "Setup complete: 500 orders in pre-migration state"
