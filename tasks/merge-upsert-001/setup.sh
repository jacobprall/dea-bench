#!/bin/bash
# Create tables and load seed data for the merge-upsert task.

psql <<'SQL'
-- Target table with 150 existing customers
CREATE TABLE IF NOT EXISTS public.customers (
    customer_id INTEGER PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(200) NOT NULL,
    updated_at TIMESTAMP NOT NULL DEFAULT now()
);

CREATE SCHEMA IF NOT EXISTS staging;

-- Staging table with incoming records
CREATE TABLE IF NOT EXISTS staging.new_customers (
    customer_id INTEGER PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(200) NOT NULL,
    updated_at TIMESTAMP NOT NULL DEFAULT now()
);

-- Insert 150 existing customers
INSERT INTO public.customers (customer_id, name, email, updated_at)
SELECT
    i,
    'Customer ' || i,
    'customer' || i || '@example.com',
    '2024-01-01 00:00:00'::timestamp
FROM generate_series(1, 150) AS i;

-- Insert 100 staging records:
--   IDs 101-150 overlap (updates)
--   IDs 151-200 are new inserts
INSERT INTO staging.new_customers (customer_id, name, email, updated_at)
SELECT
    i,
    'Updated Customer ' || i,
    'updated_customer' || i || '@example.com',
    '2024-06-01 00:00:00'::timestamp
FROM generate_series(101, 200) AS i;
SQL

echo "Setup complete: 150 existing customers, 100 staging records (50 updates + 50 new)"
