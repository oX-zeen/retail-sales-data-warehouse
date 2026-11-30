-- 1. Headline metrics. An order can contain several product lines.
SELECT ROUND(SUM(net_sales_cents) / 100.0, 2) AS net_sales_egp,
       COUNT(DISTINCT order_id) AS orders,
       SUM(quantity) AS units_sold,
       ROUND(SUM(net_sales_cents) / 100.0 / COUNT(DISTINCT order_id), 2) AS avg_order_egp
FROM fact_sales;

-- 2. Net sales by month, including months without sales.
SELECT d.year_month,
       ROUND(COALESCE(SUM(s.net_sales_cents), 0) / 100.0, 2) AS net_sales_egp
FROM dim_date AS d
LEFT JOIN fact_sales AS s ON s.date_key = d.date_key
GROUP BY d.year_month
ORDER BY d.year_month;

-- 3. Net sales by product category.
SELECT p.category,
       ROUND(SUM(s.net_sales_cents) / 100.0, 2) AS net_sales_egp
FROM fact_sales AS s
JOIN dim_product AS p ON p.product_id = s.product_id
GROUP BY p.category
ORDER BY net_sales_egp DESC, p.category;

-- 4. Net sales by store.
SELECT t.store_name,
       ROUND(SUM(s.net_sales_cents) / 100.0, 2) AS net_sales_egp
FROM fact_sales AS s
JOIN dim_store AS t ON t.store_id = s.store_id
GROUP BY t.store_id, t.store_name
ORDER BY net_sales_egp DESC, t.store_name;
