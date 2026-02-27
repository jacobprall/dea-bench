#!/bin/bash
cat > /app/merge_customers.sql << 'EOF'
INSERT INTO public.customers (customer_id, name, email, updated_at)
SELECT customer_id, name, email, updated_at
FROM staging.new_customers
ON CONFLICT (customer_id) DO UPDATE SET
    name = EXCLUDED.name,
    email = EXCLUDED.email,
    updated_at = EXCLUDED.updated_at;
EOF

psql -f /app/merge_customers.sql
