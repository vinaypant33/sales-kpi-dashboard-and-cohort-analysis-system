-- Completed orders with the customer's attributes and acquisition cohort.
-- The cohort comes from a window function rather than a join back to an
-- aggregate CTE (SQLite cannot index a CTE), and stg_customers is an indexed
-- table: together these took the build from ~100 s to well under a second.
WITH completed AS (
    SELECT o.*, MIN(o.order_month) OVER (PARTITION BY o.customer_id) AS cohort_month
    FROM stg_orders o
    WHERE o.status = 'completed'
)
SELECT
    o.order_id, o.order_date, o.order_month, o.customer_id,
    COALESCE(c.segment, 'Unknown') AS segment,
    COALESCE(c.region, 'Unknown')  AS region,
    COALESCE(c.channel, 'Unknown') AS channel,
    o.cohort_month,
    o.product_line, o.quantity, o.gross_revenue, o.net_revenue, o.cost,
    ROUND(o.net_revenue - o.cost, 2) AS gross_margin
FROM completed o
LEFT JOIN stg_customers c ON c.customer_id = o.customer_id
