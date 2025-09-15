SELECT
    c.customer_id, c.segment, c.region, c.channel, c.created_at,
    MIN(f.order_month)            AS cohort_month,
    MAX(f.order_month)            AS last_order_month,
    COUNT(f.order_id)             AS orders,
    ROUND(COALESCE(SUM(f.net_revenue), 0), 2) AS lifetime_revenue
FROM stg_customers c
LEFT JOIN fct_orders f ON f.customer_id = c.customer_id
GROUP BY c.customer_id
