-- Microsoft Fabric Warehouse T-SQL DDL
CREATE TABLE dbo.gold_fact_sales (
    order_id        VARCHAR(32)   NOT NULL,
    customer_id     VARCHAR(32)   NOT NULL,
    region          VARCHAR(16)   NOT NULL,
    category        VARCHAR(64)   NOT NULL,
    product_name    VARCHAR(128)  NOT NULL,
    order_month     VARCHAR(7)    NOT NULL,
    quantity        INT           NOT NULL,
    gross_amount_usd DECIMAL(12,2) NOT NULL,
    net_revenue_usd  DECIMAL(12,2) NOT NULL
);

CREATE TABLE dbo.gold_region_monthly_kpi (
    region                VARCHAR(16)   NOT NULL,
    order_month           VARCHAR(7)    NOT NULL,
    order_count           INT           NOT NULL,
    unique_customers      INT           NOT NULL,
    total_net_revenue_usd DECIMAL(12,2) NOT NULL
);
