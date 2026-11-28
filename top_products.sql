SELECT
    product,
    category,
    SUM(quantity) AS units,
    SUM(quantity * unit_price_cents) AS revenue_cents
FROM sales
GROUP BY product, category
ORDER BY revenue_cents DESC, product, category;
