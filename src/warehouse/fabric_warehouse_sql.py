from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List
import duckdb
from deltalake import DeltaTable


DUCKDB_CONFIG = {"threads": 1, "memory_limit": "96MB", "enable_external_access": False}


def build_and_query_warehouse(onelake_root: Path, db_path: Path) -> Dict[str, Any]:
    """
    Materialize Gold Delta tables into an analytical SQL Warehouse (DuckDB local mirror
    of Fabric Warehouse) and execute structured KPI exploration queries.
    """
    fact_df = DeltaTable(str(onelake_root / "Tables" / "gold" / "gold_fact_sales")).to_pandas()
    kpi_df = DeltaTable(str(onelake_root / "Tables" / "gold" / "gold_region_monthly_kpi")).to_pandas()

    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(db_path), config=DUCKDB_CONFIG)
    try:
        con.register("fact_src", fact_df)
        con.register("kpi_src", kpi_df)
        con.execute("CREATE OR REPLACE TABLE gold_fact_sales AS SELECT * FROM fact_src")
        con.execute("CREATE OR REPLACE TABLE gold_region_monthly_kpi AS SELECT * FROM kpi_src")
        con.execute(
            """
            CREATE OR REPLACE VIEW vw_category_revenue_ranking AS
            SELECT category,
                   COUNT(order_id) AS orders,
                   ROUND(SUM(net_revenue_usd), 2) AS total_net_revenue_usd,
                   ROUND(AVG(net_revenue_usd), 2) AS avg_order_value_usd
            FROM gold_fact_sales
            GROUP BY category
            ORDER BY total_net_revenue_usd DESC, category
            """
        )

        cat_rows = con.execute("SELECT * FROM vw_category_revenue_ranking").fetchall()
        region_rows = con.execute(
            """
            SELECT region, SUM(order_count) AS orders, ROUND(SUM(total_net_revenue_usd), 2) AS revenue_usd
            FROM gold_region_monthly_kpi
            GROUP BY region
            ORDER BY revenue_usd DESC, region
            """
        ).fetchall()
        total_rev = con.execute("SELECT COALESCE(ROUND(SUM(net_revenue_usd), 2), 0) FROM gold_fact_sales").fetchone()[0]
    finally:
        con.close()

    return {
        "total_net_revenue_usd": float(total_rev),
        "category_ranking": [
            {"category": r[0], "orders": r[1], "total_net_revenue_usd": float(r[2]), "avg_order_value_usd": float(r[3])}
            for r in cat_rows
        ],
        "region_summary": [
            {"region": r[0], "orders": int(r[1]), "revenue_usd": float(r[2])} for r in region_rows
        ],
    }
