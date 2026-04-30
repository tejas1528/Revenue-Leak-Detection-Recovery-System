-- ============================================================
-- REVENUE LEAKAGE ANALYSIS QUERIES
-- Run against the SQLite database (data/olist.db)
-- ============================================================

-- ────────────────────────────────────────────
-- LEAKAGE TYPE 1: Created but Not Paid
-- ────────────────────────────────────────────
SELECT 'Type 1: Created Not Paid' as leakage_type,
    o.order_id, o.order_status, o.order_purchase_timestamp,
    COALESCE(oi.order_value, 0) as estimated_value
FROM orders_clean o
LEFT JOIN payments_clean p ON o.order_id = p.order_id
LEFT JOIN (
    SELECT order_id, SUM(total_item_value) as order_value
    FROM order_items_clean GROUP BY order_id
) oi ON o.order_id = oi.order_id
WHERE p.order_id IS NULL;

-- ────────────────────────────────────────────
-- LEAKAGE TYPE 2: Paid but Not Delivered
-- ────────────────────────────────────────────
SELECT 'Type 2: Paid Not Delivered' as leakage_type,
    o.order_id, o.order_status,
    SUM(p.payment_value) as total_paid
FROM orders_clean o
JOIN payments_clean p ON o.order_id = p.order_id
WHERE o.order_status IN ('canceled','unavailable','created','approved','processing','invoiced')
  AND p.payment_value > 0
GROUP BY o.order_id;

-- ────────────────────────────────────────────
-- LEAKAGE TYPE 3: Payment Mismatch
-- ────────────────────────────────────────────
SELECT 'Type 3: Payment Mismatch' as leakage_type,
    oi.order_id,
    SUM(oi.total_item_value) as item_total,
    p.payment_total,
    (SUM(oi.total_item_value) - p.payment_total) as difference
FROM order_items_clean oi
JOIN (
    SELECT order_id, SUM(payment_value) as payment_total
    FROM payments_clean GROUP BY order_id
) p ON oi.order_id = p.order_id
GROUP BY oi.order_id
HAVING ABS(SUM(oi.total_item_value) - p.payment_total) > 1;

-- ────────────────────────────────────────────
-- LEAKAGE TYPE 4: Funnel Drop-off Summary
-- ────────────────────────────────────────────
SELECT 'Type 4: Funnel' as leakage_type,
    order_status,
    COUNT(*) as order_count,
    ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM orders_clean), 2) as pct
FROM orders_clean
GROUP BY order_status
ORDER BY order_count DESC;

-- ────────────────────────────────────────────
-- REVENUE AT RISK (Total)
-- ────────────────────────────────────────────
SELECT 
    SUM(CASE WHEN order_status != 'delivered' THEN 1 ELSE 0 END) as at_risk_orders,
    (SELECT SUM(p.payment_value) FROM payments_clean p 
     JOIN orders_clean o ON p.order_id = o.order_id 
     WHERE o.order_status != 'delivered') as at_risk_value,
    (SELECT SUM(payment_value) FROM payments_clean) as total_revenue
FROM orders_clean;

-- ────────────────────────────────────────────
-- KPI: Leakage by Payment Method
-- ────────────────────────────────────────────
SELECT 
    p.payment_type,
    COUNT(DISTINCT p.order_id) as orders,
    SUM(p.payment_value) as total_paid,
    SUM(CASE WHEN o.order_status != 'delivered' THEN p.payment_value ELSE 0 END) as leaked,
    ROUND(SUM(CASE WHEN o.order_status != 'delivered' THEN p.payment_value ELSE 0 END) 
          * 100.0 / SUM(p.payment_value), 2) as leak_pct
FROM payments_clean p
JOIN orders_clean o ON p.order_id = o.order_id
GROUP BY p.payment_type
ORDER BY leaked DESC;

-- ────────────────────────────────────────────
-- KPI: Monthly Leakage Trend
-- ────────────────────────────────────────────
SELECT 
    o.order_year_month,
    COUNT(DISTINCT o.order_id) as total_orders,
    SUM(p.payment_value) as total_revenue,
    SUM(CASE WHEN o.order_status != 'delivered' THEN p.payment_value ELSE 0 END) as leaked_revenue,
    ROUND(SUM(CASE WHEN o.order_status != 'delivered' THEN p.payment_value ELSE 0 END) 
          * 100.0 / NULLIF(SUM(p.payment_value), 0), 2) as leak_rate_pct
FROM orders_clean o
LEFT JOIN payments_clean p ON o.order_id = p.order_id
GROUP BY o.order_year_month
ORDER BY o.order_year_month;
