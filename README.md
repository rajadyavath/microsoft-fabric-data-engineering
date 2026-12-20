# Retail Lakehouse

This project loads a synthetic retail CSV into Bronze and Silver Delta tables,
then builds Gold sales facts and regional aggregates that you can query with
DuckDB. The pipeline runs locally using delta-rs. The
[Microsoft Fabric notebooks](notebooks/), [T-SQL](sql/) and [KQL](kql/) are
reference examples, not evidence of a run in a Fabric workspace.

**[Open the live Lakehouse](https://fabric-lakehouse-observatory.onrender.com/)** — in Gold, choose a region and select **Run query** to explore 10,000 synthetic orders. No sign-in needed; the first visit after idle can take a minute.

## Run it locally

Use Python 3.12 in a virtual environment. From the repository root:

```sh
python -m pip install -r requirements.txt
python -m uvicorn src.web_explorer:app --host 127.0.0.1 --port 7860 --workers 1
```

Open <http://127.0.0.1:7860>. The service builds the sample warehouse once at
startup in a temporary directory. The public
[GitHub Pages preview](https://rajadyavath.github.io/microsoft-fabric-data-engineering/)
is separate: it filters an exported JSON snapshot and does not run SQL.

## Results

1. Open **Silver**. The run recorded 13 Bronze rows and 11 clean orders.
   The report groups the two removed rows into a combined deduplicated-or-filtered
   count; it does not identify a reason per row.

   ![Silver stage showing 13 input rows, 11 clean orders, and 2 deduplicated or filtered rows](docs/screenshots/silver-stage.png)

2. Open **Gold**, select **APAC**, and click **Run query**. The UI displays
   the fixed, parameterized SQL and returns the three matching sales rows.

   ![Gold query in the browser with the prepared SQL, APAC parameters, and three returned rows](docs/screenshots/gold-apac-query.png)

   You can run the same read-only request without the browser:

   ```sh
   curl http://127.0.0.1:7860/api/sql-preview?region=APAC
   ```

   Both screenshots were captured from the running local app in Chromium,
   not from a Microsoft Fabric workspace.

## Rebuild the snapshot and run tests

```sh
python -m src.run_pipeline --snapshot build/snapshot.json
python -m pytest -q
```

The fixture produces 9 Gold aggregate groups and $2,134.90 net revenue.
The [saved report](site/snapshot.json) also includes an offline replay of 8
recorded events (404.47 ms P95), not a live stream. Snapshot replacement is
atomic; an explicit `--output-dir` is mutable and must be separate from the
snapshot. See the [architecture notes](docs/ARCHITECTURE.md) and
[example hosting configuration](render.yaml).

## Generated retail profile

The live app defaults to a repeatable **synthetic** 2025 retail dataset, not
customer records. It generates the CSV in temporary storage from a fixed seed.
Twelve months have different order volumes; regional mix, product, quantity and
discount vary. The generated input produces 10,000 completed orders, 250 exact
duplicate rows and 400 unique cancellations. Silver counts removals after
deduplication; the 36 Gold region/month groups are aggregates, not 36 orders.

The screenshots and figures above describe the **small sample**, not the larger profile. To reproduce
that profile in the live app, set `FABRIC_PROFILE=sample` before starting Uvicorn.
The CLI still defaults to the small sample. To request the larger dataset:

```sh
python -m src.run_pipeline --profile retail --snapshot build/retail-snapshot.json
curl 'http://127.0.0.1:7860/api/sql-preview?region=APAC&page=2'
```

The live API returns 15 rows at a time, ordered by revenue then order ID. It
counts all matching orders even for an empty page, with validated page bounds
and fixed read-only SQL. The static preview is still the checked-in small
snapshot and does not execute queries. No generated CSV or warehouse is stored
in Git.

One single-worker Linux cloud rehearsal with the configured thread limits reached
Uvicorn readiness in 2.875 s (process RSS 371,532 kB, high-water RSS 374,996 kB
at startup). APAC had 2,825 of the 10,000 orders. This is one smoke measurement,
not a throughput benchmark, a Render memory measurement, or a hosting claim.
