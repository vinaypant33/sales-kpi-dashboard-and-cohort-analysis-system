-- One row per month and segment, plus an 'All' row per month.
-- New = first completed order that month; returning = bought before and again now.
WITH by_seg AS (
    SELECT order_month AS month, segment,
           SUM(net_revenue)                AS revenue,
           SUM(gross_margin)               AS gross_margin,
           COUNT(*)                        AS orders,
           COUNT(DISTINCT customer_id)     AS active_customers,
           COUNT(DISTINCT CASE WHEN cohort_month = order_month THEN customer_id END) AS new_customers
    FROM fct_orders
    GROUP BY order_month, segment
),
all_seg AS (
    SELECT order_month AS month, 'All' AS segment,
           SUM(net_revenue), SUM(gross_margin), COUNT(*), COUNT(DISTINCT customer_id),
           COUNT(DISTINCT CASE WHEN cohort_month = order_month THEN customer_id END)
    FROM fct_orders
    GROUP BY order_month
),
unioned AS (
    SELECT * FROM by_seg UNION ALL SELECT * FROM all_seg
),
targets AS (
    SELECT month, segment, revenue_target FROM stg_targets
    UNION ALL
    SELECT month, 'All', SUM(revenue_target) FROM stg_targets GROUP BY month
)
SELECT
    u.month, u.segment,
    ROUND(u.revenue, 2)                                   AS revenue,
    ROUND(u.gross_margin, 2)                              AS gross_margin,
    ROUND(u.gross_margin / u.revenue, 4)                  AS margin_pct,
    u.orders,
    u.active_customers,
    u.new_customers,
    u.active_customers - u.new_customers                  AS returning_customers,
    ROUND(u.revenue / u.orders, 2)                        AS avg_order_value,
    t.revenue_target,
    ROUND(u.revenue / t.revenue_target, 4)                AS target_attainment
FROM unioned u
LEFT JOIN targets t ON t.month = u.month AND t.segment = u.segment
ORDER BY u.month, u.segment
