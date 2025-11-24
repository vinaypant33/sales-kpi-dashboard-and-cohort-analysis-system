-- Customer and revenue retention by acquisition cohort (month of first
-- completed order), for each segment and for 'All'.
-- customer_retention = share of the cohort that ordered N months later.
-- revenue_retention  = cohort revenue N months later / cohort revenue in month 0,
-- which can exceed 1 when surviving accounts expand.
WITH activity AS (
    SELECT customer_id, segment, cohort_month, order_month,
           (CAST(SUBSTR(order_month, 1, 4) AS INTEGER) * 12 + CAST(SUBSTR(order_month, 6, 2) AS INTEGER))
         - (CAST(SUBSTR(cohort_month, 1, 4) AS INTEGER) * 12 + CAST(SUBSTR(cohort_month, 6, 2) AS INTEGER))
               AS months_since,
           SUM(net_revenue) AS revenue
    FROM fct_orders
    GROUP BY customer_id, segment, cohort_month, order_month
),
both_levels AS (
    SELECT customer_id, segment, cohort_month, months_since, revenue FROM activity
    UNION ALL
    SELECT customer_id, 'All', cohort_month, months_since, revenue FROM activity
),
cells AS (
    SELECT cohort_month, segment, months_since,
           COUNT(DISTINCT customer_id) AS active_customers,
           SUM(revenue)                AS revenue
    FROM both_levels
    GROUP BY cohort_month, segment, months_since
),
base AS (
    SELECT cohort_month, segment, active_customers AS cohort_size, revenue AS cohort_revenue
    FROM cells WHERE months_since = 0
)
SELECT c.cohort_month, c.segment, c.months_since,
       b.cohort_size, c.active_customers,
       ROUND(c.revenue, 2)                                   AS revenue,
       ROUND(1.0 * c.active_customers / b.cohort_size, 4)    AS customer_retention,
       ROUND(c.revenue / b.cohort_revenue, 4)                AS revenue_retention
FROM cells c
JOIN base b ON b.cohort_month = c.cohort_month AND b.segment = c.segment
ORDER BY c.segment, c.cohort_month, c.months_since
