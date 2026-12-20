"""Serve the synthetic warehouse as a same-origin, read-only portfolio demo."""
from contextlib import asynccontextmanager
from pathlib import Path
import os
from tempfile import TemporaryDirectory
from typing import Literal

import duckdb
from fastapi import FastAPI, Query, Request
from fastapi.responses import FileResponse, HTMLResponse

from src.run_pipeline import ROOT, run_end_to_end_pipeline
from src.warehouse.fabric_warehouse_sql import DUCKDB_CONFIG

SITE = ROOT / "site"


@asynccontextmanager
async def lifespan(app: FastAPI):
    with TemporaryDirectory(prefix="fabric-demo-") as scratch:
        workspace = Path(scratch)
        app.state.report = run_end_to_end_pipeline(output_dir=workspace, profile=os.getenv("FABRIC_PROFILE", "retail"))
        app.state.db = workspace / "fabric_warehouse.duckdb"
        yield


app = FastAPI(title="Lakehouse Observatory", lifespan=lifespan, docs_url=None,
              redoc_url=None, openapi_url=None)


@app.get("/health")
async def health(request: Request):
    from fastapi import HTTPException

    try:
        with duckdb.connect(str(request.app.state.db), read_only=True, config=DUCKDB_CONFIG) as db:
            db.execute("SELECT 1 FROM gold_fact_sales LIMIT 1").fetchone()
    except (duckdb.Error, OSError):
        raise HTTPException(status_code=503, detail="Warehouse unavailable") from None
    return {"status": "ok", "service": "Lakehouse Observatory"}


@app.get("/api/pipeline")
async def pipeline_summary(request: Request):
    return request.app.state.report


@app.get("/api/sql-preview")
async def sql_preview(request: Request, region: Literal["APAC", "EMEA", "NA"] | None = None, page: int = Query(1, ge=1, le=1000)):
    with duckdb.connect(str(request.app.state.db), read_only=True, config=DUCKDB_CONFIG) as db:
        total = db.execute(
            "SELECT COUNT(*) FROM gold_fact_sales WHERE (? IS NULL OR region = ?)",
            [region, region],
        ).fetchone()[0]
        query = db.execute("""
            SELECT order_id, customer_id, region, category, order_month, net_revenue_usd
            FROM gold_fact_sales WHERE (? IS NULL OR region = ?)
            ORDER BY net_revenue_usd DESC, order_id LIMIT 15 OFFSET ?
        """, [region, region, (page - 1) * 15])
        fields = [column[0] for column in query.description]
        return {"rows": [dict(zip(fields, row)) for row in query.fetchall()],
                "total": total, "page": page, "page_size": 15}


@app.get("/", response_class=HTMLResponse)
async def explorer_ui():
    markup = (SITE / "index.html").read_text(encoding="utf-8")
    return HTMLResponse(markup.replace('<body>', '<body data-mode="live">'))


@app.get("/style.css")
async def style():
    return FileResponse(SITE / "style.css", media_type="text/css")


@app.get("/app.js")
async def scripts():
    return FileResponse(SITE / "app.js", media_type="text/javascript")


@app.get("/snapshot.json")
async def snapshot():
    return FileResponse(SITE / "snapshot.json", media_type="application/json")
