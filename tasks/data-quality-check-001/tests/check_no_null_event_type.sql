-- No NULL or empty event_type should remain
SELECT 'FAIL: found rows with NULL/empty event_type'
FROM public.events
WHERE event_type IS NULL OR event_type = ''
LIMIT 1
