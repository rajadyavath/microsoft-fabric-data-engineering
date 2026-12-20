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
      "Deduplicated or filtered": data.medallion.deduped_or_filtered_rows, "Delta version": data.medallion.silver_delta_version
    }],
    gold: ["Gold / warehouse output", "Gold includes order-level sales facts and aggregates by region and month. The prepared query below reads the order facts, not the aggregates.", {
      "Gold KPI groups": data.medallion.gold_kpi_rows, "Warehouse net revenue": currency.format(data.fabric_warehouse_sql.total_net_revenue_usd)
    }]
  };
}

function render(data) {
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
    ? "Run this fixed, read-only query against the current DuckDB warehouse. Both placeholders use the selected region."
    : "Reference SQL only. This view filters saved rows locally; it does not execute SQL.";
  let sequence = 0;
  function prepare() {
    ++sequence;
    const value = el("region").value;
    el("bindings").textContent = live ? "Bound parameters: " + (value ? value + ", " + value : "NULL, NULL") : "Region filters the exported rows only.";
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
  el("run").addEventListener("click", async () => {
    if (!live) return;
    const current = ++sequence, region = el("region").value;
    el("result").textContent = "Querying DuckDB…";
    try {
      const endpoint = "./api/sql-preview" + (region ? "?" + new URLSearchParams({region}) : "");
      const result = (await fetchJSON(endpoint)).rows;
      if (current !== sequence) return;
      rows(result);
      el("result").textContent = result.length + " rows · Live DuckDB query";
    } catch {
      if (current !== sequence) return;
      rows([]);
      el("result").textContent = "Live query unavailable. Try Run query again.";
    }
  });
}
if (live) el("mode").textContent = "Live inspector · Read-only DuckDB with synthetic data. Delta Lake is rebuilt at startup; this is not a Microsoft Fabric workspace.";
fetchJSON(live ? "./api/pipeline" : "./snapshot.json").then(render).catch(() => {
  el("stage-title").textContent = "Pipeline evidence unavailable. Reload to try again.";
});
