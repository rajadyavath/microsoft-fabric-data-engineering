"""Execute the real local Delta/DuckDB pipeline and optionally export its snapshot."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb
from src.ingest.onelake_bronze import ingest_csv_to_onelake_bronze
from src.transform.silver_gold_delta import transform_bronze_to_silver_and_gold
from src.warehouse.fabric_warehouse_sql import build_and_query_warehouse
from src.realtime.eventstream_analytics import analyze_eventstream

ROOT = Path(__file__).resolve().parent.parent


def run_end_to_end_pipeline(base_dir: Path | None = None, *, output_dir: Path | None = None) -> dict:
    """Read the fixtures; isolate generated data unless an output location is given."""
    if output_dir is None:
        with TemporaryDirectory(prefix="fabric-portfolio-") as temp:
            return run_end_to_end_pipeline(base_dir, output_dir=Path(temp))
    raw = (base_dir or ROOT) / "data" / "raw"
    bronze = ingest_csv_to_onelake_bronze(raw / "ecommerce_orders_sample.csv", output_dir)
    del bronze["table_path"]
    medallion = transform_bronze_to_silver_and_gold(output_dir)
    db = output_dir / "fabric_warehouse.duckdb"
    warehouse = build_and_query_warehouse(output_dir, db)
    with duckdb.connect(str(db), read_only=True) as sql:
        cursor = sql.execute("""
            SELECT order_id, customer_id, region, category, order_month, net_revenue_usd
            FROM gold_fact_sales ORDER BY net_revenue_usd DESC, order_id LIMIT 15
        """)
        fields = [d[0] for d in cursor.description]
        rows = [dict(zip(fields, row)) for row in cursor.fetchall()]
    return {
        "engine": "Local Delta Lake + DuckDB",
        "bronze": bronze,
        "medallion": medallion,
        "fabric_warehouse_sql": warehouse,
        "event_replay": analyze_eventstream(raw / "realtime_events_stream.jsonl"),
        "rows": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--snapshot", type=Path)
    args = parser.parse_args()
    report = json.dumps(run_end_to_end_pipeline(output_dir=args.output_dir), indent=2, sort_keys=True, allow_nan=False)
    if args.snapshot:
        args.snapshot.parent.mkdir(parents=True, exist_ok=True)
        args.snapshot.write_text(report + "\n", encoding="utf-8")
    else:
        print(report)


if __name__ == "__main__":
    main()
