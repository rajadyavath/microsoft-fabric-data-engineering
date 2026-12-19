from pathlib import Path
from fastapi.testclient import TestClient
from src.ingest.onelake_bronze import ingest_csv_to_onelake_bronze
from src.transform.silver_gold_delta import transform_bronze_to_silver_and_gold
from src.warehouse.fabric_warehouse_sql import build_and_query_warehouse
from src.web_explorer import app


def test_warehouse_sql_analytics(tmp_path: Path):
    root = Path(__file__).resolve().parent.parent
    onelake = tmp_path / "onelake_wh"
    ingest_csv_to_onelake_bronze(root / "data" / "raw" / "ecommerce_orders_sample.csv", onelake)
    transform_bronze_to_silver_and_gold(onelake)

    wh = build_and_query_warehouse(onelake, onelake / "warehouse.duckdb")
    assert wh["total_net_revenue_usd"] > 0
    assert len(wh["category_ranking"]) == 4
    assert {r["region"] for r in wh["region_summary"]} == {"NA", "EMEA", "APAC"}


def test_fabric_web_explorer_endpoints():
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/").status_code == 200
        assert client.get("/api/pipeline").json()["fabric_warehouse_sql"]["total_net_revenue_usd"] > 0
        assert len(client.get("/api/sql-preview").json()["rows"]) == 11
