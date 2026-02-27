#!/bin/bash
cat > /app/clean_events.sql << 'EOF'
-- Remove NULL or empty event_type
DELETE FROM public.events
WHERE event_type IS NULL OR event_type = '';

-- Remove future timestamps
DELETE FROM public.events
WHERE event_timestamp > '2025-01-01'::timestamp;

-- Remove negative user_ids
DELETE FROM public.events
WHERE user_id < 0;

-- Remove exact duplicates, keeping the row with the lowest event_id
DELETE FROM public.events a
USING public.events b
WHERE a.event_id > b.event_id
  AND a.user_id = b.user_id
  AND a.event_type = b.event_type
  AND a.event_timestamp = b.event_timestamp;
EOF

psql -f /app/clean_events.sql
