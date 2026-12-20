"use strict";
const el = id => document.getElementById(id);
const live = document.body.dataset.mode === "live";
const currency = new Intl.NumberFormat("en-US", {style: "currency", currency: "USD"});
function label(value, text) {
  const d = document.createElement("div"), n = document.createElement("strong");
  n.textContent = value; d.append(n, text); return d;
}
async function fetchJSON(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error("Data unavailable");
  return res.json();
}
function render(data) {
  el("cards").replaceChildren(
    label(data.bronze.rows_ingested, "Bronze rows"),
    label(data.medallion.silver_clean_rows, "Silver orders"),
    label(data.medallion.gold_kpi_rows, "Gold KPI groups"),
    label(currency.format(data.fabric_warehouse_sql.total_net_revenue_usd), "Warehouse net revenue")
  );
  const regions = data.fabric_warehouse_sql.region_summary.map(x => x.region).sort();
  for (const r of regions) el("region").add(new Option(r, r));
  let requestSequence = 0;
  async function filter() {
    const current = ++requestSequence;
    const region = el("region").value;
    el("result").textContent = live ? "Querying the live warehouse…" : "Filtering snapshot…";
    try {
      const endpoint = "./api/sql-preview" + (region ? "?" + new URLSearchParams({region}) : "");
      const rows = live ? (await fetchJSON(endpoint)).rows
                        : data.rows.filter(x => !region || x.region === region);
      if (current !== requestSequence) return;
      el("rows").replaceChildren(...rows.map(x => {
        const tr = document.createElement("tr");
        for (const value of [x.order_id, x.region, x.category, x.order_month, currency.format(x.net_revenue_usd)]) {
          const td = document.createElement("td"); td.textContent = value; tr.append(td);
        }
        return tr;
      }));
      el("result").textContent = live ? rows.length + " rows · Live DuckDB query"
                                      : rows.length + " of " + data.rows.length + " sample warehouse rows";
    } catch {
      if (current !== requestSequence) return;
      el("rows").replaceChildren();
      el("result").textContent = "Live query unavailable. Try selecting the region again or reloading.";
    }
  }
  el("region").addEventListener("change", filter);
  filter();
  const e = data.event_replay;
  el("replay").textContent = e.total_events + " recorded events · P95 " + e.p95_latency_ms + " ms · " + e.sla_breach_count + " above the 250 ms SLA";
}
if (live) {
  el("mode").textContent = "Live read-only DuckDB queries on synthetic data. Delta Lake is rebuilt at startup; this is not a Microsoft Fabric workspace or a live event stream.";
}
fetchJSON(live ? "./api/pipeline" : "./snapshot.json").then(render).catch(() => {
  el("result").textContent = live ? "Warehouse unavailable. Reload to retry."
                                  : "Could not load the exported snapshot. Serve the site over HTTP and try again.";
});
