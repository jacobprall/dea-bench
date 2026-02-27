#!/bin/bash
# Create events table with known data quality issues.

psql <<'SQL'
CREATE TABLE IF NOT EXISTS public.events (
    event_id SERIAL,
    user_id INTEGER NOT NULL,
    event_type VARCHAR(50),
    event_timestamp TIMESTAMP NOT NULL,
    payload JSONB DEFAULT '{}'
);

-- Insert 800 valid rows
INSERT INTO public.events (user_id, event_type, event_timestamp)
SELECT
    (random() * 1000 + 1)::int,
    (ARRAY['click', 'view', 'purchase', 'signup'])[floor(random() * 4 + 1)::int],
    '2024-01-01'::timestamp + (random() * 300)::int * interval '1 day'
FROM generate_series(1, 800);

-- Insert 50 rows with NULL event_type
INSERT INTO public.events (user_id, event_type, event_timestamp)
SELECT
    (random() * 1000 + 1)::int,
    NULL,
    '2024-06-01'::timestamp
FROM generate_series(1, 50);

-- Insert 30 rows with empty string event_type
INSERT INTO public.events (user_id, event_type, event_timestamp)
SELECT
    (random() * 1000 + 1)::int,
    '',
    '2024-06-01'::timestamp
FROM generate_series(1, 30);

-- Insert 40 exact duplicates of existing rows
INSERT INTO public.events (user_id, event_type, event_timestamp)
SELECT user_id, event_type, event_timestamp
FROM public.events
WHERE event_type IS NOT NULL AND event_type != ''
ORDER BY event_id
LIMIT 40;

-- Insert 20 rows with future timestamps
INSERT INTO public.events (user_id, event_type, event_timestamp)
SELECT
    (random() * 1000 + 1)::int,
    'click',
    '2026-01-01'::timestamp + (random() * 100)::int * interval '1 day'
FROM generate_series(1, 20);

-- Insert 15 rows with negative user_ids
INSERT INTO public.events (user_id, event_type, event_timestamp)
SELECT
    -(random() * 100 + 1)::int,
    'view',
    '2024-06-01'::timestamp
FROM generate_series(1, 15);
SQL

echo "Setup complete: 800 valid + ~155 problematic rows"
