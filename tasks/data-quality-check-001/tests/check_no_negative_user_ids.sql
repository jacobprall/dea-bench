-- No negative user_ids should remain
SELECT 'FAIL: found rows with negative user_id'
FROM public.events
WHERE user_id < 0
LIMIT 1
