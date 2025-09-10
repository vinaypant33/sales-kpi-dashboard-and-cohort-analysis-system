-- Typed, de-duplicated orders with revenue and margin per line.
-- If an order id was delivered twice, the most recently loaded row wins.
WITH ranked AS (
    SELECT *, ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY rowid DESC) AS rn
    FROM raw_orders
)
SELECT
    TRIM(order_id)                                       AS order_id,
    DATE(order_date)                                     AS order_date,
    SUBSTR(order_date, 1, 7)                             AS order_month,
    TRIM(customer_id)                                    AS customer_id,
    product_line,
    CAST(quantity AS INTEGER)                            AS quantity,
    CAST(unit_price AS REAL)                             AS unit_price,
    CAST(discount_pct AS REAL)                           AS discount_pct,
    ROUND(quantity * unit_price, 2)                      AS gross_revenue,
    ROUND(quantity * unit_price * (1 - discount_pct), 2) AS net_revenue,
    ROUND(quantity * unit_cost, 2)                       AS cost,
    LOWER(TRIM(status))                                  AS status
FROM ranked
WHERE rn = 1
