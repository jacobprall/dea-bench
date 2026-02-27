-- Ensure no duplicate customer_ids exist
SELECT 'FAIL: duplicate customer_id ' || customer_id
FROM public.customers
GROUP BY customer_id
HAVING count(*) > 1
