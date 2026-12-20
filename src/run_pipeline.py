"""Execute the real local Delta/DuckDB pipeline and optionally export its snapshot."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory

import duckdb
from src.synthetic_orders import generate_orders
from src.ingest.onelake_bronze import ingest_csv_to_onelake_bronze
from src.transform.silver_gold_delta import transform_bronze_to_silver_and_gold
from src.warehouse.fabric_warehouse_sql import build_and_query_warehouse
from src.realtime.eventstream_analytics import analyze_eventstream

from src.warehouse.fabric_warehouse_sql import DUCKDB_CONFIG

ROOT = Path(__file__).resolve().parent.parent


def run_end_to_end_pipeline(base_dir: Path | None = None, *, output_dir: Path | None = None, profile: str = "sample") -> dict:
    """Read the fixtures; isolate generated data unless an output location is given."""
    if profile not in {"sample", "retail"}:
        raise ValueError("unknown dataset profile")
    if output_dir is None:
        with TemporaryDirectory(prefix="fabric-portfolio-") as temp:
            return run_end_to_end_pipeline(base_dir, output_dir=Path(temp), profile=profile)
    raw = (base_dir or ROOT) / "data" / "raw"
    orders_path = raw / "ecommerce_orders_sample.csv"
    if profile == "retail":
        output_dir.mkdir(parents=True, exist_ok=True)
        orders_path = output_dir / "synthetic_orders.csv"
        generate_orders(orders_path)
    bronze = ingest_csv_to_onelake_bronze(orders_path, output_dir)
    del bronze["table_path"]
    medallion = transform_bronze_to_silver_and_gold(output_dir, detailed_counts=profile == "retail")
    db = output_dir / "fabric_warehouse.duckdb"
    warehouse = build_and_query_warehouse(output_dir, db)
    with duckdb.connect(str(db), read_only=True, config=DUCKDB_CONFIG) as sql:
        cursor = sql.execute("""
            SELECT order_id, customer_id, region, category, order_month, net_revenue_usd
            FROM gold_fact_sales ORDER BY net_revenue_usd DESC, order_id LIMIT 15
        """)
        fields = [d[0] for d in cursor.description]
        rows = [dict(zip(fields, row)) for row in cursor.fetchall()]
    return {
        **({"dataset": "Generated synthetic retail · 2025"} if profile == "retail" else {}),
        "engine": "Local Delta Lake + DuckDB",
        "bronze": bronze,
        "medallion": medallion,
        "fabric_warehouse_sql": warehouse,
        "event_replay": analyze_eventstream(raw / "realtime_events_stream.jsonl"),
        "rows": rows,
    }


def publish_snapshot(destination: Path, report: str) -> None:
    """Flush a complete same-directory file before replacing the last good JSON."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    staged = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n",
                                dir=destination.parent, prefix=".snapshot-", suffix=".tmp",
                                delete=False) as stream:
            staged = Path(stream.name)
            stream.write(report + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(staged, destination)
    finally:
        if staged is not None:
            staged.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--profile", choices=["sample", "retail"], default="sample")
    args = parser.parse_args()
    if args.snapshot and args.output_dir and args.snapshot.resolve().is_relative_to(args.output_dir.resolve()):
        parser.error("--snapshot must be outside the mutable --output-dir")
    report = json.dumps(run_end_to_end_pipeline(output_dir=args.output_dir, profile=args.profile), indent=2, sort_keys=True, allow_nan=False)
    if args.snapshot:
        publish_snapshot(args.snapshot, report)
    else:
        print(report)


if __name__ == "__main__":
    main()
