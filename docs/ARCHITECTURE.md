# Architecture Notes

## Medallion Delta Lakehouse Design
1. **Bronze Layer (`src/ingest/onelake_bronze.py`)**: Appends audit lineage columns (`_ingested_at_utc`, `_source_file`) and persists raw records into OneLake-structured Delta Lake tables (`Tables/bronze/bronze_orders`).
2. **Silver Layer (`src/transform/silver_gold_delta.py`)**: Deduplicates `order_id`, filters out `cancelled` orders, normalizes UTC timestamps into `order_month`, computes `net_revenue_usd`, partitions by `["region", "order_month"]`, and runs `DeltaTable.optimize.compact()` to coalesce small Parquet files.
3. **Gold & Warehouse Layer (`src/warehouse/fabric_warehouse_sql.py`)**: Materializes `gold_fact_sales` and `gold_region_monthly_kpi` Delta tables into SQL views (`vw_category_revenue_ranking`) mirroring Microsoft Fabric Warehouse T-SQL workloads (`sql/*.sql`).
4. **Real-Time Analytics (`src/realtime/eventstream_analytics.py`)**: Evaluates streaming latency percentiles (`P95`), HTTP 5xx error rates, and SLA breaches matching the KQL queries in `kql/realtime_telemetry_queries.kql`.
