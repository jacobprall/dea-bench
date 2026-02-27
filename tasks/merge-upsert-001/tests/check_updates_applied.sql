-- Verify that overlapping records (101-150) were updated, not duplicated.
-- The email in customers should match the staging email for these IDs.
SELECT 'FAIL: customer_id ' || c.customer_id || ' was not updated'
FROM public.customers c
JOIN staging.new_customers s ON c.customer_id = s.customer_id
WHERE c.email != s.email
