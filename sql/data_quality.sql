-- ============================================================
-- DATA QUALITY VALIDATION QUERIES
-- Run against the SQLite database (data/olist.db)
-- ============================================================

-- 1. Check for duplicate order_ids in orders
SELECT 'Duplicate Orders' as check_name, order_id, COUNT(*) as cnt
FROM orders_clean
GROUP BY order_id
HAVING COUNT(*) > 1;

-- 2. Orders with multiple payment records (expected for installments)
SELECT 'Multi-Payment Orders' as check_name, order_id, COUNT(*) as cnt
FROM payments_clean
GROUP BY order_id
HAVING COUNT(*) > 1;

-- 3. Negative payment values
SELECT 'Negative Payments' as check_name, order_id, payment_value
FROM payments_clean
WHERE payment_value < 0;

-- 4. Zero-value payments
SELECT 'Zero Payments' as check_name, order_id, payment_type, payment_value
FROM payments_clean
WHERE payment_value = 0;

-- 5. Orders without any payment
SELECT 'Orphan Orders' as check_name, o.order_id, o.order_status
FROM orders_clean o
LEFT JOIN payments_clean p ON o.order_id = p.order_id
WHERE p.order_id IS NULL;

-- 6. Payments without matching order
SELECT 'Orphan Payments' as check_name, p.order_id, p.payment_value
FROM payments_clean p
LEFT JOIN orders_clean o ON p.order_id = o.order_id
WHERE o.order_id IS NULL;

-- 7. Orders delivered before purchase (timestamp error)
SELECT 'Bad Timestamps' as check_name, order_id,
       order_purchase_timestamp, order_delivered_customer_date
FROM orders_clean
WHERE order_delivered_customer_date < order_purchase_timestamp
  AND order_delivered_customer_date IS NOT NULL;

-- 8. Payment vs Item value reconciliation
SELECT 'Value Mismatch' as check_name,
    oi.order_id,
    SUM(oi.total_item_value) as item_total,
    p.payment_total,
    ABS(SUM(oi.total_item_value) - p.payment_total) as difference
FROM order_items_clean oi
JOIN (
    SELECT order_id, SUM(payment_value) as payment_total
    FROM payments_clean GROUP BY order_id
) p ON oi.order_id = p.order_id
GROUP BY oi.order_id
HAVING ABS(SUM(oi.total_item_value) - p.payment_total) > 5;

-- 9. Validate: Total Orders = Paid + Unpaid
SELECT 
    (SELECT COUNT(DISTINCT order_id) FROM orders_clean) as total_orders,
    (SELECT COUNT(DISTINCT o.order_id) FROM orders_clean o 
     JOIN payments_clean p ON o.order_id = p.order_id) as orders_with_payment,
    (SELECT COUNT(DISTINCT o.order_id) FROM orders_clean o 
     LEFT JOIN payments_clean p ON o.order_id = p.order_id 
     WHERE p.order_id IS NULL) as orders_without_payment;
