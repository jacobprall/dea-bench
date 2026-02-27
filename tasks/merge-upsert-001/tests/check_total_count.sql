-- After upsert: 150 original + 50 net new = 200 total
-- Returns rows only on failure (query returning rows = FAIL)
SELECT 'FAIL: expected 200 customers, got ' || count(*)
FROM public.customers
HAVING count(*) != 200
