from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List
import numpy as np


def analyze_eventstream(jsonl_path: Path, latency_sla_ms: float = 250.0) -> Dict[str, Any]:
    """
    Compute regional streaming KPIs (P95 latency, error rate, SLA breach events)
    mirroring Microsoft Fabric Real-Time Analytics / KQL Eventhouse queries.
    """
    events: List[Dict[str, Any]] = [
        json.loads(line) for line in jsonl_path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]
    if not events:
        return {"total_events": 0, "error_rate_pct": 0.0, "p95_latency_ms": 0.0, "sla_breaches": []}

    latencies = np.array([float(e["latency_ms"]) for e in events], dtype=float)
    errors = [e for e in events if int(e["status"]) >= 500]
    breaches = [e for e in events if float(e["latency_ms"]) > latency_sla_ms]

    by_region: Dict[str, Dict[str, Any]] = {}
    for e in events:
        reg = e["region"]
        entry = by_region.setdefault(reg, {"events": 0, "errors": 0, "latencies": []})
        entry["events"] += 1
        if int(e["status"]) >= 500:
            entry["errors"] += 1
        entry["latencies"].append(float(e["latency_ms"]))

    region_metrics = {
        reg: {
            "events": v["events"],
            "errors": v["errors"],
            "avg_latency_ms": round(float(np.mean(v["latencies"])), 2),
        }
        for reg, v in by_region.items()
    }

    return {
        "total_events": len(events),
        "error_rate_pct": round((len(errors) / len(events)) * 100.0, 2),
        "p95_latency_ms": round(float(np.percentile(latencies, 95)), 2),
        "sla_breach_count": len(breaches),
        "sla_breaches": breaches,
        "by_region": region_metrics,
    }
