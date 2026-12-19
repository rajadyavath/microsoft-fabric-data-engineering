from pathlib import Path
from deltalake import DeltaTable
from src.ingest.onelake_bronze import ingest_csv_to_onelake_bronze
from src.transform.silver_gold_delta import transform_bronze_to_silver_and_gold


def test_bronze_silver_gold_delta_pipeline(tmp_path: Path):
    root = Path(__file__).resolve().parent.parent
    onelake = tmp_path / "onelake_test"

    bronze_stats = ingest_csv_to_onelake_bronze(
        root / "data" / "raw" / "ecommerce_orders_sample.csv",
        onelake,
    )
    assert bronze_stats["rows_ingested"] == 13
    assert (onelake / "Tables" / "bronze" / "bronze_orders" / "_delta_log").exists()

    medallion = transform_bronze_to_silver_and_gold(onelake)
    # 13 raw rows -> 1 duplicate ORD-1003 + 1 cancelled ORD-1006 removed => 11 clean rows
    assert medallion["silver_clean_rows"] == 11
    assert medallion["deduped_or_filtered_rows"] == 2

    silver_dt = DeltaTable(str(onelake / "Tables" / "silver" / "silver_orders"))
    assert "region" in silver_dt.metadata().partition_columns
    assert "order_month" in silver_dt.metadata().partition_columns
