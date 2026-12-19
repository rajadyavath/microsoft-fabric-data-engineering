import json
from pathlib import Path

from src.run_pipeline import run_end_to_end_pipeline


def test_report_reconciles_persisted_stages(tmp_path: Path):
    r = run_end_to_end_pipeline(output_dir=tmp_path)
    assert r["bronze"]["rows_ingested"] == 13
    assert r["medallion"]["silver_clean_rows"] == len(r["rows"]) == 11
    assert r["event_replay"]["total_events"] == 8
    assert len({row["order_id"] for row in r["rows"]}) == 11
    revenue = round(sum(row["net_revenue_usd"] for row in r["rows"]), 2)
    assert r["fabric_warehouse_sql"]["total_net_revenue_usd"] == revenue
    assert (tmp_path / "fabric_warehouse.duckdb").is_file()
    json.dumps(r, allow_nan=False)


def test_missing_source_is_not_replaced_with_mock_output(tmp_path: Path):
    import pytest

    with pytest.raises(FileNotFoundError):
        run_end_to_end_pipeline(base_dir=tmp_path)
