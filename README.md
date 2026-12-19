# Fabric-Style Lakehouse & Warehouse Explorer

> **Medallion Lakehouse Architecture (Bronze → Silver → Gold) • OneLake Delta Tables • PySpark Notebooks • Fabric Warehouse SQL • Real-Time Analytics**

An end-to-end data engineering implementation modeled on **Microsoft Fabric** patterns—ingesting datasets into OneLake-structured **Delta Lake** tables, running deduplication and **partitioned Delta compaction**, querying **Gold fact and aggregate tables** via Warehouse SQL, and computing streaming telemetry SLAs.

---

## Architecture

![Fabric Lakehouse Architecture](docs/architecture.svg)

```mermaid
flowchart LR
    RAW["CSV & JSONL Datasets"] --> BRZ["Bronze Delta Table (OneLake)"]
    BRZ --> SLV["Silver Partitioned Delta (region, order_month + Compact)"]
    SLV --> GLD["Gold Facts + Monthly KPI"]
    GLD --> WH["Fabric Warehouse SQL Views & T-SQL"]
    RAW --> KQL["Real-Time Analytics (P95 Latency & SLA Breaches)"]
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

## Quick Start

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

# Execute complete Bronze -> Silver -> Gold -> Warehouse SQL -> Real-Time pipeline
python -m src.run_pipeline
```

### Run Automated Tests

```bash
pytest -v
```

## Verified execution boundary

The local pipeline writes real Delta Lake tables using delta-rs, queries materialized
Gold tables with DuckDB, and replays a small synthetic JSONL fixture. The Fabric
notebooks, T-SQL and KQL are reference implementations for an appropriately
configured Microsoft Fabric workspace; they are not executed by this local demo or
the GitHub workflow. Local compaction is not Fabric V-Order, the Gold example is a
fact table and a regional aggregate (not a complete dimensional warehouse), and
the telemetry example is a replay, not a live Eventstream. No subscription is
needed for local execution or the static demo.

From the repository root, after installing requirements:

```bash
python -m pytest -q
python -m src.run_pipeline --output-dir build/lakehouse --snapshot site/snapshot.json
python -m http.server 8000 --bind 127.0.0.1 --directory site
```

Open http://127.0.0.1:8000 and filter Gold rows by region. Omit `--output-dir`
to isolate the Delta and DuckDB files in a temporary directory. The JSON snapshot
is a derived artifact; GitHub Actions regenerates it from the checked-in fixtures.
For the live local API instead, use `uvicorn src.web_explorer:app`.

### Sample run

The included synthetic fixtures produce **13 Bronze rows**, **11 Silver orders**,
**9 Gold KPI groups**, and **$2,134.90** net revenue. The telemetry replay covers
eight events, with P95 latency **404.47 ms** and two events over 250 ms.
For this small dataset Silver compaction added zero files; no performance claim is made.
The local Python 3.12 suite passed six checks including the CLI pipeline's output
contract and FastAPI endpoints. This is a portfolio example, not production throughput evidence.
