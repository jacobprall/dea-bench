-- No future timestamps should remain
SELECT 'FAIL: found rows with future timestamps'
FROM public.events
WHERE event_timestamp > '2025-01-01'::timestamp
LIMIT 1
