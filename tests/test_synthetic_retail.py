from hashlib import sha256

from fastapi.testclient import TestClient

from src.synthetic_orders import generate_orders
from src.web_explorer import app


def test_generated_csv_is_reproducible(tmp_path):
    files = [tmp_path / name for name in ("first.csv", "second.csv")]
    for path in files:
        generate_orders(path)
    assert sha256(files[0].read_bytes()).digest() == sha256(files[1].read_bytes()).digest()
    assert len(files[0].read_text().splitlines()) == 10651


def test_generated_pipeline_counts_and_pagination(monkeypatch):
    monkeypatch.setenv("FABRIC_PROFILE", "retail")
    with TestClient(app) as client:
        report = client.get("/api/pipeline").json()
        assert "synthetic" in report["dataset"]
        assert report["bronze"]["rows_ingested"] == 10650
        stage = report["medallion"]
        assert [stage[k] for k in ("silver_clean_rows", "duplicate_rows", "cancelled_orders",
                                    "other_filtered_orders", "gold_kpi_rows")] == [10000, 250, 400, 0, 36]
        assert sum(r["orders"] for r in report["fabric_warehouse_sql"]["region_summary"]) == 10000
        first = client.get("/api/sql-preview", params={"region": "APAC"}).json()
        second = client.get("/api/sql-preview", params={"region": "APAC", "page": 2}).json()
        assert first["total"] == second["total"] > 15
        assert [first["page"], second["page"]] == [1, 2]
        assert all(r["region"] == "APAC" for r in first["rows"] + second["rows"])
        assert len({r["order_id"] for r in first["rows"] + second["rows"]}) == 30
        assert client.get("/api/sql-preview?page=0").status_code == 422
        assert client.get("/api/sql-preview?page=1001").status_code == 422
        beyond = client.get("/api/sql-preview?page=1000").json()
        assert beyond["rows"] == [] and beyond["total"] == 10000
