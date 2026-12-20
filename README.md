# Fabric-Style Lakehouse & Warehouse Explorer

A data engineering project that turns messy synthetic order records into queryable business metrics. The **verified runnable implementation uses local Delta Lake (delta-rs) and DuckDB**. PySpark, OneLake, T-SQL and KQL examples show how the pattern could be implemented in Microsoft Fabric; they were not executed in a Fabric workspace.

[Open the public Lakehouse Observatory](https://rajadyavath.github.io/microsoft-fabric-data-engineering/) · [Architecture](#architecture) · [Recorded query output](#sample-run)

## Architecture

```mermaid
flowchart TD
  subgraph LOCAL["Verified local pipeline"]
    CSV["Synthetic order CSV"] --> BR["Bronze Delta · raw rows and audit fields"]
    BR --> SI["Silver Delta · clean, deduplicate and partition"]
    SI --> GO["Gold Delta · sales facts and KPI groups"]
    GO --> DU["DuckDB · warehouse queries"]
    JSONL["Synthetic latency JSONL"] --> REPLAY["Offline replay · P95 and SLA checks"]
    DU --> SNAP["Generated snapshot JSON"]
    REPLAY --> SNAP
  end
  SNAP --> SITE["Public GitHub Pages dashboard · no live warehouse"]
  subgraph REFERENCE["Microsoft Fabric references · not executed in Fabric"]
    NB["OneLake / PySpark notebooks"] --> WH["Fabric Warehouse T-SQL"]
    KQL["KQL SLA examples"]
  end
```

### What's Inside
- **Fabric PySpark Notebooks (`notebooks/`)**:
  - `01_bronze_ingestion.ipynb` — Raw OneLake ingestion with audit columns
  - `02_silver_transformation_delta.ipynb` — Window deduplication, V-Order, partitioning & `OPTIMIZE ZORDER`
  - `03_gold_star_schema_optimization.ipynb` — Gold KPI aggregations & `VACUUM`
- **Runnable Local Delta + DuckDB Engine (`src/`)**:
  - Uses real **`deltalake`** (`_delta_log` ACID transaction logs + Parquet compaction) and **DuckDB** so the full Medallion pipeline runs locally without needing an active Azure Fabric capacity!
- **Fabric Warehouse T-SQL (`sql/`) & Real-Time KQL (`kql/`)**:
  - `sql/01_warehouse_ddl.sql`, `02_analytical_queries.sql`, `03_kpi_views.sql`
  - `kql/realtime_telemetry_queries.kql`

---

## Verified execution boundary

The local pipeline writes real Delta Lake tables using delta-rs, queries materialized
Gold tables with DuckDB, and replays a small synthetic JSONL fixture. The Fabric
notebooks, T-SQL and KQL are reference implementations for an appropriately
configured Microsoft Fabric workspace; they are not executed by this local demo or
the GitHub workflow. Local compaction is not Fabric V-Order, the Gold example is a
fact table and a regional aggregate (not a complete dimensional warehouse), and
the telemetry example is a replay, not a live Eventstream. No subscription is
needed for local execution or the static demo.

## Run locally

Use a Python virtual environment and install `requirements.txt`. From the repository root:

```bash
python -m pytest -q
python -m src.run_pipeline --output-dir build/lakehouse --snapshot site/snapshot.json
python -m http.server 8000 --bind 127.0.0.1 --directory site
```

Open http://127.0.0.1:8000 and filter Gold rows by region. Omit `--output-dir`
to isolate the Delta and DuckDB files in a temporary directory. The JSON snapshot
is a derived artifact; GitHub Actions regenerates it from the checked-in fixtures.
For the live local API instead, use `uvicorn src.web_explorer:app`.

## Sample run

![DuckDB query result showing net revenue and order count by region](docs/lakehouse-query-evidence.svg)

*Figure drawn from the recorded local pipeline output in [snapshot.json](site/snapshot.json), not from the Fabric service.*

The included synthetic fixtures produce **13 Bronze rows**, **11 Silver orders**,
**9 Gold KPI groups**, and **$2,134.90** net revenue. The telemetry replay covers
eight events, with P95 latency **404.47 ms** and two events over 250 ms.
For this small dataset Silver compaction added zero files; no performance claim is made.
The local Python 3.12 suite passed six checks including the CLI pipeline's output
contract and FastAPI endpoints. This is a portfolio example, not production throughput evidence.

### Live frontend and read-only backend

After installing the locked `requirements.txt` on Python 3.12, start the local
service:

```bash
python -m uvicorn src.web_explorer:app --host 127.0.0.1 --port 7860 --workers 1
```

Visit http://127.0.0.1:7860. The same-origin dashboard reads the pipeline summary
from `GET /api/pipeline`; changing the Region dropdown makes an actual
parameterized DuckDB query via `GET /api/sql-preview?region=APAC`. The query
accepts only APAC, EMEA or NA (or no filter), and returns at most 15 rows. The
DuckDB file is built once in a disposable directory at startup and opened
read-only by the API. No public endpoint accepts uploads, writes, SQL text or
batch restart requests. `GET /health` checks warehouse accessibility. The
separate GitHub Pages version remains a static snapshot, with no backend.

`render.yaml` describes a single free web service: a pinned Python runtime, a
single Uvicorn worker, bounded concurrency and DuckDB limits; no paid disk or
managed database. Free instances can sleep and must rebuild synthetic data
on restart. This is a toy-data portfolio workload, not a capacity benchmark,
real-time Eventstream, or a deployment into Microsoft Fabric.

CLI `--snapshot` writes a complete JSON file beside the destination and then
replaces it atomically. Keep it outside `--output-dir`, which contains mutable
Delta/DuckDB files and is not a cross-engine transaction. Use fresh output
directories for reproducible reports (persistent Delta versions advance).
