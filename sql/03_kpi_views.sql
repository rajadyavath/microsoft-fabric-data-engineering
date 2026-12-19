-- Fabric Warehouse Analytical KPI Views
CREATE OR ALTER VIEW dbo.vw_category_revenue_ranking AS
SELECT
    category,
    COUNT(order_id) AS orders,
    ROUND(SUM(net_revenue_usd), 2) AS total_net_revenue_usd,
    ROUND(AVG(net_revenue_usd), 2) AS avg_order_value_usd
FROM dbo.gold_fact_sales
GROUP BY category;
