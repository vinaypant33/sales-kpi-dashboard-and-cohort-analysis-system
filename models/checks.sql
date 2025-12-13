-- Data checks run after every refresh. Each query returns the number of
-- offending rows; the name line says the check name and its severity.

-- name: fct_orders_unique_order_id | error
SELECT COUNT(*) FROM (SELECT order_id FROM fct_orders GROUP BY order_id HAVING COUNT(*) > 1);

-- name: no_negative_revenue | error
SELECT COUNT(*) FROM fct_orders WHERE net_revenue < 0 OR gross_revenue < 0;

-- name: discount_in_range | error
SELECT COUNT(*) FROM stg_orders WHERE discount_pct < 0 OR discount_pct > 0.5;

-- name: revenue_reconciles_to_staging | error
SELECT CASE WHEN ABS(
    (SELECT COALESCE(SUM(net_revenue), 0) FROM fct_orders)
  - (SELECT COALESCE(SUM(net_revenue), 0) FROM stg_orders WHERE status = 'completed')) > 0.01
THEN 1 ELSE 0 END;

-- name: kpi_mart_matches_fact | error
SELECT CASE WHEN ABS(
    (SELECT SUM(revenue) FROM mart_monthly_kpis WHERE segment = 'All')
  - (SELECT SUM(net_revenue) FROM fct_orders)) > 1.0
THEN 1 ELSE 0 END;

-- name: orders_have_known_customer | warn
SELECT COUNT(*) FROM fct_orders WHERE segment = 'Unknown';

-- name: every_month_has_targets | warn
SELECT COUNT(*) FROM mart_monthly_kpis WHERE segment = 'All' AND revenue_target IS NULL;

-- name: unknown_status_values | warn
SELECT COUNT(*) FROM stg_orders WHERE status NOT IN ('completed', 'cancelled');
