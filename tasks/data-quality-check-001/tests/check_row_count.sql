-- After cleanup, exactly 800 valid rows should remain
SELECT 'FAIL: expected 800 rows, got ' || count(*)
FROM public.events
HAVING count(*) != 800
