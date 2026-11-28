"use strict";

const byId = (id) => document.getElementById(id);
const money = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
const usd = (cents) => money.format(cents / 100);

function add(parent, tag, text) {
  const element = document.createElement(tag);
  element.textContent = text;
  parent.append(element);
  return element;
}

function fillChoices(id, options) {
  const group = byId(id);
  options.forEach(([value, text], index) => {
    const label = add(group, "label", "");
    const input = add(label, "input", "");
    input.type = "radio";
    input.name = id;
    input.value = value;
    input.checked = index === 0;
    add(label, "span", text);
  });
}

function selected(id) {
  return byId(id).querySelector("input:checked").value;
}

function renderRevenue(daily) {
  const category = selected("category");
  const date = selected("date");
  const chart = byId("chart");
  const totals = new Map();
  for (const row of daily) {
    if ((category && row.category !== category) || (date && row.order_date !== date)) continue;
    totals.set(row.order_date, (totals.get(row.order_date) || 0) + Number(row.revenue_cents));
  }
  const values = [...totals.values()];
  byId("revenue").textContent = usd(values.reduce((sum, amount) => sum + amount, 0));
  chart.replaceChildren();
  if (!values.length) add(chart, "p", "No sales match these filters.");
  const max = Math.max(1, ...values);
  for (const [day, amount] of totals) {
    const row = add(chart, "div", "");
    row.className = "bar-row";
    const label = add(row, "time", day.slice(5).replace("-", "/"));
    label.dateTime = day;
    const track = add(row, "div", "");
    track.className = "bar-track";
    track.setAttribute("aria-hidden", "true");
    const bar = add(track, "div", "");
    bar.className = "bar";
    bar.style.width = `${amount / max * 100}%`;
    add(row, "strong", usd(amount));
  }
}

function init({ daily, products, rejections, runs }) {
  const categories = [...new Set(daily.map((row) => row.category))].sort();
  const dates = [...new Set(daily.map((row) => row.order_date))].sort();
  const dateLabel = new Intl.DateTimeFormat("en-US", {
    month: "short", day: "numeric", timeZone: "UTC"
  });
  fillChoices("category", [["", "All categories"], ...categories.map((name) => [name, name])]);
  fillChoices("date", [["", "All dates"], ...dates.map((date) => [
    date, dateLabel.format(new Date(date))
  ])]);
  for (const id of ["category", "date"]) {
    byId(id).addEventListener("change", () => renderRevenue(daily));
  }
  renderRevenue(daily);

  for (const product of products) {
    const row = add(byId("products"), "tr", "");
    add(row, "th", product.product).scope = "row";
    add(row, "td", product.units);
    add(row, "td", usd(product.revenue_cents));
  }
  for (const rejection of rejections) {
    const row = add(byId("rejections"), "details", "");
    add(row, "summary", `${rejection.source}, line ${rejection.source_line}`);
    add(row, "p", rejection.reason);
  }

  const total = daily.reduce((sum, row) => sum + Number(row.revenue_cents), 0);
  fillChoices("run", [["0", "First load"], ["1", "Replay"]]);
  const renderRun = () => {
    const stats = byId("run-stats");
    const run = runs[Number(selected("run"))];
    stats.replaceChildren();
    for (const label of ["Inserted", "Replayed", "Rejected"]) {
      const pair = add(stats, "div", "");
      add(pair, "dt", label);
      add(pair, "dd", run[label.toLowerCase()]);
    }
    byId("comparison").textContent = selected("run") === "1"
      ? `No new rows inserted. Revenue stayed at ${usd(total)}.`
      : `The first load produced ${usd(total)} in revenue.`;
  };
  byId("run").addEventListener("change", renderRun);
  renderRun();
  byId("dashboard").hidden = false;
  byId("status").textContent = "";
  byId("status").hidden = true;
}

fetch("reports.json")
  .then((response) => {
    if (!response.ok) throw new Error("Report request failed");
    return response.json();
  })
  .then(init)
  .catch(() => { byId("status").textContent = "The pipeline reports could not be loaded. Refresh to try again."; });
