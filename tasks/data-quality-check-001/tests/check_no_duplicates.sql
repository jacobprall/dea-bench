-- No exact duplicates should remain
SELECT 'FAIL: found duplicate rows'
FROM public.events
GROUP BY user_id, event_type, event_timestamp
HAVING count(*) > 1
LIMIT 1
