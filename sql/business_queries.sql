-- name: monthly_trend
WITH monthly AS (
    SELECT CAST(date_trunc('month', date) AS DATE) AS month,
           SUM(revenue) AS revenue,
           SUM(units_sold) AS units
    FROM sales_clean
    GROUP BY 1
)
SELECT month,
       ROUND(revenue, 0) AS revenue,
       units,
       ROUND(100.0 * (revenue - LAG(revenue) OVER (ORDER BY month))
             / LAG(revenue) OVER (ORDER BY month), 1) AS mom_growth_pct
FROM monthly
ORDER BY month;

-- name: sku_ranking
SELECT sku_id, sku_name, category,
       ROUND(SUM(revenue), 0) AS revenue,
       SUM(units_sold) AS units,
       ROUND(100.0 * SUM(revenue) / SUM(SUM(revenue)) OVER (), 1) AS revenue_share_pct,
       RANK() OVER (ORDER BY SUM(revenue) DESC) AS revenue_rank
FROM sales_clean
GROUP BY sku_id, sku_name, category
ORDER BY revenue_rank;

-- name: region_yoy_growth
WITH yearly AS (
    SELECT region, YEAR(date) AS yr, SUM(revenue) AS revenue
    FROM sales_clean
    WHERE region <> 'Unknown'
    GROUP BY region, YEAR(date)
)
SELECT region,
       ROUND(MAX(CASE WHEN yr = 2024 THEN revenue END), 0) AS revenue_2024,
       ROUND(MAX(CASE WHEN yr = 2025 THEN revenue END), 0) AS revenue_2025,
       ROUND(100.0 * (MAX(CASE WHEN yr = 2025 THEN revenue END)
             / MAX(CASE WHEN yr = 2024 THEN revenue END) - 1), 1) AS yoy_growth_pct
FROM yearly
GROUP BY region
ORDER BY yoy_growth_pct DESC;

-- name: channel_mix_quarterly
WITH q AS (
    SELECT CAST(date_trunc('quarter', date) AS DATE) AS quarter,
           channel,
           SUM(revenue) AS revenue
    FROM sales_clean
    GROUP BY 1, 2
)
SELECT quarter, channel,
       ROUND(revenue, 0) AS revenue,
       ROUND(100.0 * revenue / SUM(revenue) OVER (PARTITION BY quarter), 1) AS share_pct
FROM q
ORDER BY quarter, channel;

-- name: discount_effectiveness
WITH by_discount AS (
    SELECT discount_pct,
           COUNT(*) AS n_rows,
           AVG(units_sold) AS avg_units,
           AVG(revenue) AS avg_revenue
    FROM sales_clean
    GROUP BY discount_pct
)
SELECT discount_pct, n_rows,
       ROUND(avg_units, 2) AS avg_units,
       ROUND(avg_revenue, 1) AS avg_revenue,
       ROUND(100.0 * (avg_units / FIRST_VALUE(avg_units) OVER (ORDER BY discount_pct) - 1), 1) AS unit_lift_pct,
       ROUND(100.0 * (avg_revenue / FIRST_VALUE(avg_revenue) OVER (ORDER BY discount_pct) - 1), 1) AS revenue_lift_pct
FROM by_discount
ORDER BY discount_pct;

-- name: category_seasonality
WITH monthly AS (
    SELECT category, MONTH(date) AS month_num, SUM(revenue) AS revenue
    FROM sales_clean
    GROUP BY 1, 2
)
SELECT category, month_num,
       ROUND(100.0 * revenue / AVG(revenue) OVER (PARTITION BY category), 0) AS seasonality_index
FROM monthly
ORDER BY category, month_num;

-- name: category_yoy_growth
SELECT category,
       ROUND(SUM(CASE WHEN YEAR(date) = 2024 THEN revenue END), 0) AS revenue_2024,
       ROUND(SUM(CASE WHEN YEAR(date) = 2025 THEN revenue END), 0) AS revenue_2025,
       ROUND(100.0 * (SUM(CASE WHEN YEAR(date) = 2025 THEN revenue END)
             / SUM(CASE WHEN YEAR(date) = 2024 THEN revenue END) - 1), 1) AS yoy_growth_pct
FROM sales_clean
GROUP BY category
ORDER BY yoy_growth_pct DESC;

-- name: sku_pareto
WITH s AS (
    SELECT sku_name, SUM(revenue) AS revenue
    FROM sales_clean
    GROUP BY 1
)
SELECT sku_name,
       ROUND(revenue, 0) AS revenue,
       ROUND(100.0 * SUM(revenue) OVER (ORDER BY revenue DESC) / SUM(revenue) OVER (), 1) AS cumulative_share_pct
FROM s
ORDER BY revenue DESC;