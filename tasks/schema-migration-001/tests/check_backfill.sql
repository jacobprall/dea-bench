-- Verify total_with_tax was backfilled correctly (within rounding tolerance)
SELECT 'FAIL: order_id ' || order_id || ' has wrong total_with_tax'
FROM public.orders
WHERE total_with_tax IS NULL
   OR abs(total_with_tax - total_amount * 1.08) > 0.01
