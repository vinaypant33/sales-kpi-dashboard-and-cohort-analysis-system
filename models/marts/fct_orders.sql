-- Completed orders with the customer's attributes and acquisition cohort.
WITH completed AS (
    SELECT * FROM stg_orders WHERE status = 'completed'
),
first_order AS (
    SELECT customer_id, MIN(order_month) AS cohort_month FROM completed GROUP BY customer_id
)
SELECT
    o.order_id, o.order_date, o.order_month, o.customer_id,
    COALESCE(c.segment, 'Unknown') AS segment,
    COALESCE(c.region, 'Unknown')  AS region,
    COALESCE(c.channel, 'Unknown') AS channel,
    f.cohort_month,
    o.product_line, o.quantity, o.gross_revenue, o.net_revenue, o.cost,
    ROUND(o.net_revenue - o.cost, 2) AS gross_margin
FROM completed o
JOIN first_order f ON f.customer_id = o.customer_id
LEFT JOIN stg_customers c ON c.customer_id = o.customer_id
