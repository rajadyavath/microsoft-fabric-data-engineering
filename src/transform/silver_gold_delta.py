from __future__ import annotations

from pathlib import Path
import pandas as pd
import pyarrow as pa
from deltalake import DeltaTable, write_deltalake


def transform_bronze_to_silver_and_gold(onelake_root: Path, *, detailed_counts: bool = False) -> dict:
    """
    Execute Medallion Silver -> Gold transformations over Delta Lake tables:
    1. Deduplicate order_id, filter cancelled orders, cast timestamps, compute net_revenue_usd.
    2. Write partitioned Silver Delta table (partitioned by region, order_month).
    3. Build Gold Star Schema Delta tables (gold_fact_sales & gold_dim_region_kpi) and run compaction.
    """
    bronze_path = onelake_root / "Tables" / "bronze" / "bronze_orders"
    silver_path = onelake_root / "Tables" / "silver" / "silver_orders"
    gold_fact_path = onelake_root / "Tables" / "gold" / "gold_fact_sales"
    gold_kpi_path = onelake_root / "Tables" / "gold" / "gold_region_monthly_kpi"

    df = DeltaTable(str(bronze_path)).to_pandas()
    raw_count = len(df)

    # Deduplicate and standardize
    df = df.drop_duplicates(subset=["order_id"], keep="last").copy()
    duplicate_rows = raw_count - len(df)
    cancelled_orders = int(df["order_status"].eq("cancelled").sum())
    df = df[df["order_status"] == "completed"].copy()
    df["order_ts"] = pd.to_datetime(df["order_timestamp"], utc=True)
    df["order_month"] = df["order_ts"].dt.strftime("%Y-%m")
    df["gross_amount_usd"] = (df["quantity"] * df["unit_price_usd"]).round(2)
    df["net_revenue_usd"] = (df["gross_amount_usd"] * (1.0 - df["discount_pct"])).round(2)

    silver_path.mkdir(parents=True, exist_ok=True)
    write_deltalake(
        str(silver_path),
        pa.Table.from_pandas(df, preserve_index=False),
        mode="overwrite",
        partition_by=["region", "order_month"],
    )

    # Optimize Silver Delta table via file compaction (V-Order / Optimize equivalent)
    silver_dt = DeltaTable(str(silver_path))
    compact_stats = silver_dt.optimize.compact()

    # Gold Star Schema: Fact Sales & Region Monthly KPI Aggregations
    fact_cols = [
        "order_id",
        "customer_id",
        "region",
        "category",
        "product_name",
        "order_month",
        "quantity",
        "gross_amount_usd",
        "net_revenue_usd",
    ]
    fact_df = df[fact_cols].copy()
    gold_fact_path.mkdir(parents=True, exist_ok=True)
    write_deltalake(
        str(gold_fact_path),
        pa.Table.from_pandas(fact_df, preserve_index=False),
        mode="overwrite",
        partition_by=["region"],
    )

    kpi_df = (
        fact_df.groupby(["region", "order_month"], as_index=False)
        .agg(
            order_count=("order_id", "count"),
            unique_customers=("customer_id", "nunique"),
            total_net_revenue_usd=("net_revenue_usd", "sum"),
        )
        .sort_values(["order_month", "total_net_revenue_usd"], ascending=[True, False])
    )
    kpi_df["total_net_revenue_usd"] = kpi_df["total_net_revenue_usd"].round(2)

    gold_kpi_path.mkdir(parents=True, exist_ok=True)
    write_deltalake(
        str(gold_kpi_path),
        pa.Table.from_pandas(kpi_df, preserve_index=False),
        mode="overwrite",
    )

    return {
        **({"duplicate_rows": duplicate_rows, "cancelled_orders": cancelled_orders,
            "other_filtered_orders": raw_count - duplicate_rows - cancelled_orders - len(df)} if detailed_counts else {}),
        "bronze_rows": raw_count,
        "silver_clean_rows": len(df),
        "deduped_or_filtered_rows": raw_count - len(df),
        "gold_kpi_rows": len(kpi_df),
        "silver_compact_files_added": compact_stats.get("numFilesAdded", 0),
        "silver_delta_version": DeltaTable(str(silver_path)).version(),
    }
