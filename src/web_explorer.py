from __future__ import annotations

from pathlib import Path
from typing import Any, Dict
from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from src.run_pipeline import run_end_to_end_pipeline

ROOT_DIR = Path(__file__).resolve().parent.parent
app = FastAPI(title="Microsoft Fabric Lakehouse & Warehouse Explorer", version="1.0.0")

@app.get("/health")
def health() -> Dict[str, str]:
    return {"status": "ok", "service": "Microsoft Fabric Lakehouse Explorer"}

@app.get("/api/pipeline")
def pipeline_summary() -> Dict[str, Any]:
    return run_end_to_end_pipeline(ROOT_DIR)

@app.get("/api/sql-preview")
def sql_preview() -> Dict[str, Any]:
    return {"rows": run_end_to_end_pipeline(ROOT_DIR)["rows"]}

@app.get("/", response_class=HTMLResponse)
def explorer_ui() -> HTMLResponse:
    return HTMLResponse(
        """<!DOCTYPE html>
<html lang=\"en\">
<head>
  <meta charset=\"UTF-8\" />
  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\" />
  <title>Microsoft Fabric Lakehouse Explorer</title>
  <style>
    :root { --bg:#0a0d14; --panel:#11131e; --border:#22262e; --accent:#06b6d4; --accent2:#fbbf24; --text:#e2e8f0; --muted:#94a3b8; --radius:12px; --shadow:rgba(0,0,0,0.35); }
    *{box-sizing:border-box}
    body{margin:0;font-family:system-ui,-apple-system,sans-serif;background:var(--bg);color:var(--text);padding:24px;min-height:100vh;}
    .wrap{max-width:1100px;margin:auto;}
    header{display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid var(--border);padding-bottom:16px;}
    .logo{width:32px;height:32px;}
    .badge{background:rgba(6,182,212,.15);border:1px solid rgba(6,182,212,.4);color:#67e8f9;padding:4px 10px;border-radius:999px;font-size:12px;}
    .card{background:var(--panel);border:1px solid var(--border);border-radius:var(--radius);padding:20px;margin-bottom:16px;box-shadow:0 4px 8px var(--shadow);}
    button{padding:10px 16px;border:none;border-radius:10px;background:linear-gradient(135deg,var(--accent),var(--accent2));color:#020617;font-weight:800;cursor:pointer;}
    pre,table{background:#020617;border:1px solid #1e293b;border-radius:10px;padding:12px;font-size:12px;overflow:auto;}
    th,td{border-bottom:1px solid #1e293b;padding:8px;text-align:left;}
    th{color:#67e8f9;font-family:monospace;}
    .intro{font-size:14px;color:var(--muted);margin-top:8px;}
  </style>
</head>
<body>
  <div class=\"wrap\">
    <header>
      <div style=\"display:flex;align-items:center;gap:8px;\">
        <img src=\"/logo.svg\" alt=\"logo\" class=\"logo\" />
        <h1 style=\"margin:0;font-size:22px;\">Microsoft Fabric Lakehouse &amp; Warehouse Explorer</h1>
      </div>
      <span class=\"badge\" id=\"status-badge\">Ready</span>
    </header>

    <div class=\"card intro\">
      <strong>Explore your Medallion Delta pipeline</strong> – run the end‑to‑end ETL, view a JSON summary, and inspect the top 15 rows of the gold fact table.
    </div>

    <div class=\"card\">
      <button onclick=\"loadAll()\">Re‑run Medallion Pipeline</button>
    </div>

    <div class=\"grid\" style=\"display:grid;grid-template-columns:1fr 1fr;gap:16px;\">
      <div class=\"card\">
        <strong>Pipeline Summary (JSON)</strong>
        <pre id=\"summary\">Loading…</pre>
      </div>
      <div class=\"card\">
        <strong>Gold Fact Sales – Top 15</strong>
        <div id=\"tbl\">Loading…</div>
      </div>
    </div>

    <script>
      async function loadAll(){
        const [p, s] = await Promise.all([
          fetch('/api/pipeline').then(r=>r.json()),
          fetch('/api/sql-preview').then(r=>r.json())
        ]);
        document.getElementById('summary').textContent = JSON.stringify(p, null, 2);
        const rows = s.rows || [];
        let html = '<table><thead><tr><th>order_id</th><th>region</th><th>category</th><th>month</th><th>net_usd</th></tr></thead><tbody>';
        for(const r of rows){
          html += `<tr><td>${r.order_id}</td><td>${r.region}</td><td>${r.category}</td><td>${r.order_month}</td><td>$${r.net_revenue_usd}</td></tr>`;
        }
        html += '</tbody></table>';
        document.getElementById('tbl').innerHTML = html;
      }
      loadAll();
    </script>
  </div>
</body>
</html>"""
    )
