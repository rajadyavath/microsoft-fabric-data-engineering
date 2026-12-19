-- Analytical SQL exploration queries for Fabric Warehouse
-- 1. Regional Revenue & MoM Growth
SELECT
    region,
    order_month,
    order_count,
    total_net_revenue_usd,
    LAG(total_net_revenue_usd) OVER (PARTITION BY region ORDER BY order_month) AS prev_month_revenue_usd
FROM dbo.gold_region_monthly_kpi
ORDER BY region, order_month;

-- 2. Top Product Categories by Net Revenue
SELECT
    category,
    COUNT(order_id) AS completed_orders,
    SUM(net_revenue_usd) AS net_revenue_usd,
    AVG(net_revenue_usd) AS avg_order_value_usd
FROM dbo.gold_fact_sales
GROUP BY category
ORDER BY net_revenue_usd DESC;
