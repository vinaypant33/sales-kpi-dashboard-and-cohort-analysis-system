SELECT
    TRIM(customer_id)  AS customer_id,
    segment,
    region,
    channel,
    DATE(created_at)   AS created_at
FROM raw_customers
