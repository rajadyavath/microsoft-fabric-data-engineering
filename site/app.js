"use strict";
const el = id => document.getElementById(id);
const currency = new Intl.NumberFormat("en-US", {style: "currency", currency: "USD"});
function label(value, text) {
  const d = document.createElement("div"), n = document.createElement("strong");
  n.textContent = value; d.append(n, text); return d;
}
function render(data) {
  el("cards").replaceChildren(
    label(data.bronze.rows_ingested, "Bronze rows"),
    label(data.medallion.silver_clean_rows, "Silver orders"),
    label(data.medallion.gold_kpi_rows, "Gold KPI groups"),
    label(currency.format(data.fabric_warehouse_sql.total_net_revenue_usd), "Warehouse net revenue")
  );
  const regions = [...new Set(data.rows.map(x => x.region))].sort();
  for (const r of regions) el("region").add(new Option(r, r));
  function filter() {
    const r = el("region").value;
    const rows = data.rows.filter(x => !r || x.region === r);
    el("rows").replaceChildren(...rows.map(x => {
      const tr = document.createElement("tr");
      for (const value of [x.order_id, x.region, x.category, x.order_month, currency.format(x.net_revenue_usd)]) {
        const td = document.createElement("td"); td.textContent = value; tr.append(td);
      }
      return tr;
    }));
    el("result").textContent = rows.length + " of " + data.rows.length + " sample warehouse rows";
  }
  el("region").addEventListener("change", filter);
  filter();
  const e = data.event_replay;
  el("replay").textContent = e.total_events + " recorded events · P95 " + e.p95_latency_ms + " ms · " + e.sla_breach_count + " above the 250 ms SLA";
}
fetch("./snapshot.json").then(r => {
  if (!r.ok) throw new Error("Snapshot not available");
  return r.json();
}).then(render).catch(() => {
  el("result").textContent = "Could not load the exported snapshot. Serve the site over HTTP and try again.";
});
