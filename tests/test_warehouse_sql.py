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


def test_fabric_web_explorer_endpoints(monkeypatch):
    monkeypatch.setenv("FABRIC_PROFILE", "sample")
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/").status_code == 200
        assert client.get("/api/pipeline").json()["fabric_warehouse_sql"]["total_net_revenue_usd"] > 0
        assert len(client.get("/api/sql-preview").json()["rows"]) == 11

        page = client.get("/")
        assert 'data-mode="live"' in page.text
        assert client.get("/app.js").status_code == 200
        assert client.get("/style.css").status_code == 200
        region_rows = client.get("/api/sql-preview", params={"region": "APAC"}).json()["rows"]
        assert region_rows and all(r["region"] == "APAC" for r in region_rows)
        assert client.get("/api/sql-preview", params={"region": "unknown"}).status_code == 422
        assert client.post("/api/sql-preview").status_code == 405
        assert client.get("/docs").status_code == 404
        assert client.get("/snapshot.json").json()["engine"] == "Local Delta Lake + DuckDB"


def test_public_queries_do_not_rebuild_pipeline(monkeypatch):
    monkeypatch.setenv("FABRIC_PROFILE", "sample")
    def unavailable(*args, **kwargs):
        raise AssertionError("batch pipeline must not run again")

    with TestClient(app) as client:
        monkeypatch.setattr("src.web_explorer.run_end_to_end_pipeline", unavailable)
        assert client.get("/api/pipeline").status_code == 200
        assert client.get("/api/sql-preview").status_code == 200


def test_inspector_displays_the_executed_prepared_statement():
    import inspect
    import re
    from src.web_explorer import ROOT, sql_preview

    markup = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
    displayed = re.search(r'<code id="fixed-sql">(.*?)</code>', markup, re.S)
    executed = re.search(r'\.execute\("""(.*?)"""', inspect.getsource(sql_preview), re.S)
    assert displayed and executed
    assert displayed[1].split() == executed[1].split()
