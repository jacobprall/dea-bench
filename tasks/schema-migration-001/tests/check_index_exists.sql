-- Verify an index exists on the status column
SELECT 'FAIL: no index on status column'
WHERE NOT EXISTS (
    SELECT 1
    FROM pg_indexes
    WHERE tablename = 'orders'
      AND indexdef LIKE '%status%'
)
