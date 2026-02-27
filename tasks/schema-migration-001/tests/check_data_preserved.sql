-- Verify all 500 rows still exist after migration
SELECT 'FAIL: expected 500 orders, got ' || count(*)
FROM public.orders
HAVING count(*) != 500
