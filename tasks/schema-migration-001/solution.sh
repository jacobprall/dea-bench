#!/bin/bash
cat > /app/migrate_orders.sql << 'EOF'
ALTER TABLE public.orders ADD COLUMN IF NOT EXISTS status VARCHAR(20) NOT NULL DEFAULT 'pending';
ALTER TABLE public.orders ADD COLUMN IF NOT EXISTS total_with_tax NUMERIC(12, 2);

UPDATE public.orders SET total_with_tax = total_amount * 1.08;

CREATE INDEX IF NOT EXISTS idx_orders_status ON public.orders (status);
EOF

psql -f /app/migrate_orders.sql
