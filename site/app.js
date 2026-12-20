"use strict";
const el = id => document.getElementById(id);
const live = document.body.dataset.mode === "live";
const currency = new Intl.NumberFormat("en-US", {style: "currency", currency: "USD"});

async function fetchJSON(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error("Data unavailable");
  return res.json();
}

function stageFacts(data) {
  return {
    bronze: ["Bronze / source capture", "The source CSV is written to a Bronze Delta table. These measurements describe the ingested data, not the cleaned output.", {
      "Input rows": data.bronze.rows_ingested, "Data files": data.bronze.files_count, "Delta version": data.bronze.delta_version
    }],
    silver: ["Silver / clean orders", "Bronze is transformed into clean order rows. The report records one combined count for deduplication and filtering; it does not break down individual reasons.", {
      "Input rows": data.medallion.bronze_rows, "Clean orders": data.medallion.silver_clean_rows,
      ...(data.medallion.duplicate_rows === undefined
        ? {"Deduplicated or filtered": data.medallion.deduped_or_filtered_rows}
        : {"Duplicate rows removed": data.medallion.duplicate_rows, "Cancelled orders removed": data.medallion.cancelled_orders,
          "Other filtered orders": data.medallion.other_filtered_orders}),
      "Delta version": data.medallion.silver_delta_version
    }],
    gold: ["Gold / warehouse output", "Gold includes order-level sales facts and aggregates by region and month. The prepared query below reads the order facts, not the aggregates.", {
      "Clean sales orders": data.medallion.silver_clean_rows, "Gold KPI groups": data.medallion.gold_kpi_rows, "Warehouse net revenue": currency.format(data.fabric_warehouse_sql.total_net_revenue_usd)
    }]
  };
}

function render(data) {
  if (live && data.dataset) el("mode").textContent = data.dataset + " · Live read-only DuckDB. Not a Microsoft Fabric workspace.";
  const stages = stageFacts(data);
  const buttons = [...el("stages").querySelectorAll("button")];
  for (const {region} of data.fabric_warehouse_sql.region_summary.slice().sort((a,b) => a.region.localeCompare(b.region))) {
    el("region").add(new Option(region, region));
  }
  const e = data.event_replay;
  el("replay").textContent = e.total_events + " recorded events · P95 " + e.p95_latency_ms + " ms · " + e.sla_breach_count + " above the 250 ms SLA";
  function stage(name) {
    const [title, purpose, facts] = stages[name];
    el("stage-title").textContent = title;
    el("stage-purpose").textContent = purpose;
    el("stage-facts").replaceChildren(...Object.entries(facts).map(([label, value]) => {
      const row = document.createElement("div"), dt = document.createElement("dt"), dd = document.createElement("dd");
      dt.textContent = label; dd.textContent = value; row.append(dt, dd); return row;
    }));
    for (const button of buttons) button.setAttribute("aria-pressed", String(button.dataset.stage === name));
    el("query").hidden = el("replay-panel").hidden = name !== "gold";
  }
  for (const button of buttons) button.addEventListener("click", () => stage(button.dataset.stage));
  el("stages").hidden = false;
  stage("bronze");

  function rows(items) {
    el("rows").replaceChildren(...items.map(x => {
      const tr = document.createElement("tr");
      for (const value of [x.order_id, x.region, x.category, x.order_month, currency.format(x.net_revenue_usd)]) {
        const td = document.createElement("td"); td.textContent = value; tr.append(td);
      }
      return tr;
    }));
  }
  el("query-note").textContent = live
    ? "Run this fixed, read-only query against the current DuckDB warehouse. The first two parameters bind the selected region, and the last parameter is the row offset."
    : "Reference SQL only. This view filters saved rows locally; it does not execute SQL.";
  let sequence = 0;
  let page = 1;
  const format = new Intl.NumberFormat("en-US");
  function showBindings(region, target) {
    const pair = region ? region + ", " + region : "NULL, NULL";
    el("bindings").textContent = "Bound parameters: " + pair + ", offset " + (target - 1) * 15;
  }
  function prepare() {
    ++sequence;
    const value = el("region").value;
    page = 1;
    el("pagination").hidden = true;
    if (live) showBindings(value, page);
    else el("bindings").textContent = "Region filters the exported rows only.";
    if (live) {
      rows([]);
      el("result").textContent = "Ready. Select Run query to fetch rows.";
    } else {
      const saved = data.rows.filter(x => !value || x.region === value);
      rows(saved);
      el("result").textContent = saved.length + " of " + data.rows.length + " saved rows · No SQL executed";
    }
  }
  el("run").hidden = !live;
  el("region").addEventListener("change", prepare);
  prepare();
  async function run(target) {
    if (!live) return;
    const current = ++sequence, region = el("region").value;
    el("pagination").hidden = true;
    rows([]);
    showBindings(region, target);
    el("result").textContent = "Querying DuckDB…";
    try {
      const params = new URLSearchParams({page: target});
      if (region) params.set("region", region);
      const result = await fetchJSON("./api/sql-preview?" + params);
      if (current !== sequence) return;
      page = result.page;
      rows(result.rows);
      const end = (page - 1) * result.page_size + result.rows.length;
      const start = result.rows.length ? end - result.rows.length + 1 : 0;
      el("result").textContent = (result.rows.length ? format.format(start) + "–" + format.format(end) : "0") +
        " of " + format.format(result.total) + " orders · Live DuckDB query";
      el("pagination").hidden = result.total <= result.page_size;
      el("previous").disabled = page <= 1;
      el("next").disabled = end >= result.total;
    } catch {
      if (current !== sequence) return;
      rows([]);
      el("result").textContent = "Live query unavailable. Try Run query again.";
    }
  }
  el("run").addEventListener("click", () => run(1));
  el("previous").addEventListener("click", () => run(page - 1));
  el("next").addEventListener("click", () => run(page + 1));
}
if (live) el("mode").textContent = "Live inspector · Read-only DuckDB with synthetic data. Delta Lake is rebuilt at startup; this is not a Microsoft Fabric workspace.";
fetchJSON(live ? "./api/pipeline" : "./snapshot.json").then(render).catch(() => {
  el("stage-title").textContent = "Pipeline evidence unavailable. Reload to try again.";
});
