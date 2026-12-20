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


def test_atomic_snapshot_failure(tmp_path, monkeypatch):
    import pytest
    from src.run_pipeline import publish_snapshot

    snapshot = tmp_path / "snapshot.json"
    publish_snapshot(snapshot, '{"state":"good"}')

    def fail_replace(staged, destination):
        assert staged.read_bytes() == b'{"state":"new"}\n'
        raise OSError("injected replace error")

    monkeypatch.setattr("src.run_pipeline.os.replace", fail_replace)
    with pytest.raises(OSError, match="injected"):
        publish_snapshot(snapshot, '{"state":"new"}')
    assert snapshot.read_bytes() == b'{"state":"good"}\n'
    assert list(tmp_path.iterdir()) == [snapshot]


def test_cli_rebuild_preserves_last_good_on_failure(tmp_path):
    import subprocess
    import sys

    root = Path(__file__).resolve().parents[1]
    snapshot = tmp_path / "published" / "snapshot.json"
    cmd = [sys.executable, "-m", "src.run_pipeline", "--snapshot", str(snapshot)]
    subprocess.run(cmd, cwd=root, check=True, capture_output=True, timeout=90)
    before = snapshot.read_bytes()
    assert before == (root / "site" / "snapshot.json").read_bytes()
    blocker = tmp_path / "not-a-directory"
    blocker.touch()
    failure = subprocess.run([*cmd, "--output-dir", str(blocker)], cwd=root,
                             capture_output=True, timeout=90)
    assert failure.returncode != 0 and snapshot.read_bytes() == before
    assert list(snapshot.parent.iterdir()) == [snapshot]
    subprocess.run(cmd, cwd=root, check=True, capture_output=True, timeout=90)
    assert snapshot.read_bytes() == before
