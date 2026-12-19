from pathlib import Path
from src.realtime.eventstream_analytics import analyze_eventstream


def test_realtime_eventstream_metrics():
    root = Path(__file__).resolve().parent.parent
    stats = analyze_eventstream(root / "data" / "raw" / "realtime_events_stream.jsonl", latency_sla_ms=250.0)
    assert stats["total_events"] == 8
    assert stats["error_rate_pct"] == 25.0
    assert stats["sla_breach_count"] == 2
    assert stats["p95_latency_ms"] > 350.0
