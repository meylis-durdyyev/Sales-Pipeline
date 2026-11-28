SELECT
    order_date,
    category,
    COUNT(DISTINCT order_id) AS orders,
    SUM(quantity) AS units,
    SUM(quantity * unit_price_cents) AS revenue_cents
FROM sales
GROUP BY order_date, category
ORDER BY order_date, category;
