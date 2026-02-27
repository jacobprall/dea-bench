-- Verify both new columns exist
SELECT 'FAIL: missing column ' || expected_col
FROM (VALUES ('status'), ('total_with_tax')) AS t(expected_col)
WHERE expected_col NOT IN (
    SELECT column_name
    FROM information_schema.columns
    WHERE table_schema = 'public' AND table_name = 'orders'
)
