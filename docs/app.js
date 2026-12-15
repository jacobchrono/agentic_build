"use strict";
const $ = (s) => document.querySelector(s);
const main = $("#main");
const fmt = (v, n = 1) =>
  Number.isFinite(v)
    ? v.toLocaleString("en-US", {
        minimumFractionDigits: n,
        maximumFractionDigits: n,
      })
    : "—";
const signed = (v, n = 1) => (v > 0 ? "+" : "") + fmt(v, n);
const pct = (v) => (Number.isFinite(v) ? fmt(v, 2) + "%" : "—");
const money = (v) =>
  Number.isFinite(v)
    ? (v < 0 ? "−" : "") + "$" + fmt(Math.abs(v) / 1e9, 2) + "B"
    : "—";
const day = (d) =>
  new Date(d.slice(0, 10) + "T00:00:00Z").toLocaleDateString("en-US", {
    timeZone: "UTC",
    month: "short",
    day: "numeric",
    year: "numeric",
  });
const delta = (v, u = "%") =>
  Number.isFinite(v)
    ? `<span class="delta ${v < 0 ? "down" : "up"}">${signed(v, u === " pp" ? 2 : 1)}${u}</span>`
    : "—";
const accession = (c, id) =>
  `https://www.sec.gov/Archives/edgar/data/${Number(c.cik)}/${id.replaceAll("-", "")}/${id}-index.htm`;
const filing = (c, id, title) =>
  `<a target="_blank" rel="noopener" href="${accession(c, id)}">${title} →</a>`;
const labels = {
  sales: "Revenue",
  salesGrowth: "Revenue YoY",
  gross: "Gross profit",
  grossMargin: "Gross margin",
  op: "Operating income",
  opMargin: "Operating margin",
  interest: "Net interest income",
  fees: "Noninterest income",
  profit: "Net income",
  profitMargin: "Net margin",
  profitGrowth: "Net income YoY",
  eps: "Diluted EPS ($)",
  assets: "Total assets",
  cash: "Cash & equivalents",
  inventory: "Inventory",
  currentAssets: "Current assets",
  currentDebt: "Current liabilities",
  currentRatio: "Current ratio",
  debt: "Long-term debt, noncurrent",
  liabilities: "Total liabilities",
  equity: "Stockholders’ equity",
  totalEquity: "Equity incl. noncontrolling interests",
  redeemable: "Redeemable noncontrolling interests",
  temporaryParent: "Temporary equity, parent",
  temporaryTotal: "Total temporary equity",
  ocf: "Operating cash flow",
  capex: "Capital spending",
  fcf: "Free cash flow",
  fcfMargin: "FCF margin",
  fcfGrowth: "FCF YoY",
  dividends: "Dividends paid",
  buybacks: "Stock repurchases",
};
const format = (k, v) =>
  k.endsWith("Margin") || k.endsWith("Growth")
    ? pct(v)
    : k === "eps" || k === "currentRatio"
      ? fmt(v, 2)
      : money(v);
const state = {
  symbol: "AAPL",
  period: "quarterly",
  chart: "earnings",
  order: "sales",
  direction: -1,
  query: "",
  industry: "",
  lookback: 21,
};
let data,
  bonds,
  view,
  company,
  series,
  plots = [];
function period(r) {
  return r.label === "FY" ? day(r.end) : r.label + " · " + day(r.end);
}
function switcher(key, choices, active) {
  return (
    '<div class="switch">' +
    choices
      .map(
        ([v, title]) =>
          `<button data-${key}="${v}" aria-pressed="${active === v}">${title}</button>`,
      )
      .join("") +
    "</div>"
  );
}
function path(values, x, y) {
  // A missing value breaks the line, preventing interpolation over absent facts.
  return values
    .map((v, i) =>
      Number.isFinite(v)
        ? (i && Number.isFinite(values[i - 1]) ? "L" : "M") + x(i) + " " + y(v)
        : "",
    )
    .join(" ");
}
function spark(values) {
  let nums = values.filter(Number.isFinite);
  if (nums.length < 2) return "";
  let min = Math.min(...nums),
    range = Math.max(...nums) - min || 1;
  let d = path(
    values,
    (i) => 2 + (i * 84) / (values.length - 1),
    (v) => 31 - ((v - min) / range) * 27,
  );
  let color = "#3874c9";
  return `<svg class="spark" aria-hidden="true" viewBox="0 0 88 35"><path d="${d}" stroke="${color}" fill="none" stroke-width="2" stroke-linejoin="round"/></svg>`;
}
function plot(title, points, keys, type, formatter) {
  const id = plots.push({ title, points, keys, type, formatter }) - 1;
  return `<div class="legend">${keys.map((k, i) => `<span class="key ${i ? "alt" : ""}">${k}</span>`).join("")}</div><div class="chart" id="chart${id}"><svg role="group" aria-label="${title}"></svg><div class="tip"></div></div>`;
}
function draw({ points, keys, type, formatter }, idx) {
  const box = $("#chart" + idx),
    svg = box.querySelector("svg"),
    tip = box.querySelector(".tip");
  const w = svg.clientWidth,
    h = svg.clientHeight;
  const nums = points.flatMap((p) => p.values.filter(Number.isFinite));
  if (!nums.length) {
    svg.innerHTML = '<text x="10" y="40">No comparable observations</text>';
    return;
  }
  const tenors = type === "tenor-bars",
    bars = tenors || type === "bar",
    min = Math.min(...nums),
    max = Math.max(...nums);
  const lo = tenors
      ? Math.floor(Math.min(0, min))
      : bars
        ? Math.min(0, min)
        : min - 0.09 * (max - min || 1),
    hi = tenors
      ? Math.max(1, Math.ceil(max + 0.15))
      : (bars ? Math.max(max, 0) : max) + 0.1 * (max - lo || 1);
  const left = tenors ? 35 : 54,
    top = 12,
    bottom = h - 30,
    right = w - (tenors ? 4 : 16);
  const y = (v) => bottom - ((v - lo) / (hi - lo)) * (bottom - top);
  const step = (right - left) / (bars ? points.length : points.length - 1);
  const x = (i) => left + (i + (bars ? 0.5 : 0)) * step;
  const colors = ["#386dde", "#0baa92"];
  let html = "";
  const ticks = tenors ? hi - lo : 4;
  for (let i = 0; i <= ticks; i++) {
    const v = lo + ((hi - lo) * i) / ticks;
    html += `<line x1="${left}" x2="${right}" y1="${y(v)}" y2="${y(v)}" stroke="#e4ebf3"/><text x="${left - 8}" y="${y(v) + 4}" text-anchor="end">${formatter(v, true)}</text>`;
  }
  if (lo < 0 && hi > 0)
    html += `<path stroke="#9eafc3" d="M${left} ${y(0)}H${right}"/>`;
  const interval = tenors ? 1 : Math.max(1, Math.ceil((bars ? 53 : 31) / step));
  points.forEach((p, i) => {
    if ((points.length - 1 - i) % interval === 0)
      html += `<text text-anchor="middle" x="${x(i)}" y="${h - 7}">${p.label}</text>`;
  });
  keys.forEach((_, j) => {
    let values = points.map((p) => p.values[j]);
    if (!bars)
      html += `<path d="${path(values, x, y)}" stroke="${colors[j]}" fill="none" stroke-linejoin="round" stroke-width="2.6"/>`;
    values.forEach((v, i) => {
      if (!Number.isFinite(v)) return;
      let size = Math.min(27, step * 0.35);
      html += bars
        ? `<rect x="${x(i) + (j ? 1 : -size - 1)}" y="${Math.min(y(v), y(0))}" width="${size}" height="${Math.abs(y(0) - y(v))}" rx="2" fill="${colors[j]}"/>`
        : `<circle cx="${x(i)}" cy="${y(v)}" r="3.5" fill="${colors[j]}" stroke="white"/>`;
    });
  });
  points.forEach((p, i) => {
    const a = Math.max(left - 6, x(i) - step / 2);
    html += `<rect class="hot" tabindex="0" x="${a}" y="0" width="${Math.min(right + 7, x(i) + step / 2) - a}" height="${bottom}"/>`;
  });
  svg.innerHTML = html;
  svg.querySelectorAll(".hot").forEach((el, i) => {
    const p = points[i];
    const text = [
      p.title,
      ...keys.map((k, j) => k + "   " + formatter(p.values[j], false)),
    ].join("\n");
    el.setAttribute("aria-label", text);
    const show = () => {
      tip.textContent = text;
      tip.className = "tip show" + (i < points.length / 2 ? " right" : "");
    };
    el.onfocus = el.onpointerenter = el.onclick = show;
    el.onblur = el.onpointerleave = () => (tip.className = "tip");
  });
}
function marketPanel() {
  const { symbol, exchange, profile, coverShares } = company;
  const market = exchange.toUpperCase();
  const instrument =
    "https://www.tradingview.com/symbols/" + market + "-" + symbol + "/";
  return `<div class="row issuer-info"><div><p class="muted">SEC business address · ${profile.location} &nbsp; / &nbsp; SIC ${profile.sic} · ${profile.industry}</p>
 ${coverShares ? `<p class="muted">Shares outstanding · ${fmt(coverShares.value, 0)} on ${day(coverShares.date)} · ${filing(company, coverShares.id, "SEC cover page")}</p>` : ""}</div>
 <div class="tools"><a id="website" target="_blank" rel="noopener noreferrer" href="${profile.website}">Company website →</a>
 <a id="priceLink" target="_blank" rel="noopener noreferrer" href="${instrument}">${symbol} price →</a>
 <button id="stock" aria-expanded="false" aria-controls="quotes">Show TradingView chart</button>
 <button id="news" aria-expanded="false" aria-controls="headlines">Company news</button></div></div>
 <section class="panel external" id="quotes" hidden><div class="row"><h2>${symbol} · Stock price</h2><span class="muted">External chart · Quotes may be delayed</span></div></section>
 <section class="panel external" id="headlines" hidden><div class="row"><h2>${company.name} in the news</h2>
 <div class="tools"><a href="${instrument}news/" id="newsLink" target="_blank" rel="noopener noreferrer">TradingView news →</a>
 <a href="https://news.google.com/search?q=${encodeURIComponent(company.name + " " + symbol + " stock")}&amp;hl=en-US&amp;gl=US&amp;ceid=US:en" target="_blank" rel="noopener noreferrer">Google News →</a></div></div>
 <p class="note">External coverage from TradingView. Headlines may include opinion. Check the original articles and <a href="#financials">SEC disclosures</a>.</p></section>`;
}
function toggleWidget(kind) {
  const news = kind === "news";
  const button = document.getElementById(kind);
  const panel = document.getElementById(button.getAttribute("aria-controls"));
  const label = news ? "Company news" : "Show TradingView chart";
  if (panel.hidden) {
    const frame = document.createElement("iframe");
    frame.referrerPolicy = "no-referrer";
    frame.title =
      company.symbol +
      (news ? " news" : " price and volume") +
      " from TradingView";
    frame.src =
      "quote.html?" +
      new URLSearchParams({
        symbol: company.exchange.toUpperCase() + ":" + company.symbol,
        kind,
      });
    panel.append(frame);
  } else panel.querySelector("iframe").remove();
  panel.hidden = !panel.hidden;
  button.textContent = panel.hidden
    ? label
    : news
      ? "Close news"
      : "Close TradingView chart";
  button.setAttribute("aria-expanded", String(!panel.hidden));
}
function trailingPanel() {
  const t = company.ttm;
  const metrics = [
    ["Revenue", money(t.sales)],
    ["Revenue YoY", pct(t.salesGrowth)],
    ["Net income", money(t.profit)],
    ["Net margin", pct(t.profitMargin)],
    [
      "Margin YoY",
      Number.isFinite(t.marginChange) ? signed(t.marginChange, 2) + " pp" : "—",
    ],
    ["Return on assets", pct(t.roa)],
    ["Operating cash flow", money(t.ocf)],
    ["Free cash flow", money(t.fcf)],
  ];
  return `<section class="panel trailing"><div class="row"><h2>Trailing 12 months</h2><span class="muted">Through ${day(company.quarterly.at(-1).end)}</span></div>
 ${!Number.isFinite(t.sales) ? '<p class="warn">Withheld due to a gap, delay, amendment or reconciliation issue. <a href="#financials">Review individual filings →</a></p>' : `<dl>${metrics.map(([label, v]) => `<div><dt>${label}</dt><dd>${v}</dd></div>`).join("")}</dl>`}
 </section>`;
}
const itemLabels = {
  1.01: "Material agreement",
  1.02: "Agreement termination",
  1.05: "Cybersecurity incident",
  2.01: "Acquisition or disposition",
  2.02: "Operating results",
  2.03: "Financial obligation",
  2.05: "Exit or disposal costs",
  2.06: "Impairment",
  3.01: "Listing notice",
  3.02: "Unregistered sale",
  3.03: "Shareholder rights",
  5.02: "Directors, officers or compensation",
  5.03: "Charter, bylaws or fiscal year",
  5.07: "Shareholder vote",
  7.01: "Regulation FD",
  8.01: "Other events",
  9.01: "Statements or exhibits",
};
function disclosures() {
  return `<section class="panel tablePanel"><div class="row"><h2>Recent 8-K disclosures</h2><a href="https://www.sec.gov/edgar/browse/?CIK=${company.cik}" target="_blank" rel="noopener">EDGAR history →</a></div>
 <div class="scroll"><table class="reports"><thead><tr><th>Filed</th><th>SEC items</th><th>Original report</th></tr></thead><tbody>
 ${company.profile.reports.map((f) => `<tr><td>${day(f.filed)}</td><td>${f.items.map((k) => k + " " + (itemLabels[k] || "")).join(" · ") || "See filing"}</td><td>${filing(company, f.id, f.form)}</td></tr>`).join("")}
 </tbody></table></div><p class="note">Item descriptions summarize SEC categories. Open the filing to read the company’s disclosure.</p></section>`;
}

function header() {
  const r = series.at(-1);
  const options = [...data.issuers]
    .sort((a, b) => a.symbol.localeCompare(b.symbol))
    .map(
      (c) =>
        `<option title="${c.name}" value="${c.symbol}" ${c === company ? "selected" : ""}>${c.symbol}</option>`,
    )
    .join("");
  return `<section class="row title"><div><div class="label"><select class="company" id="company" aria-label="Select ticker">${options}</select><h1>${company.name}</h1></div>
 <p class="sub">${company.exchange} &nbsp;·&nbsp; ${company.sector} &nbsp; / &nbsp; ${r.label} ended ${day(r.end)} &nbsp; · &nbsp; ${filing(company, r.id, r.form)}</p></div>
 <div class="tools">${switcher(
   "period",
   [
     ["quarterly", "Quarterly"],
     ["annual", "Annual"],
   ],
   state.period,
 )}<button id="csv">↓ &nbsp;Export CSV</button></div></section>
 ${marketPanel()}
 ${company.lag ? '<p class="warn">Delayed filing coverage. Check the dates before comparing companies.</p>' : ""}`;
}
function kpis() {
  const r = series.at(-1);
  const prior = series.find(
    (row) =>
      row.label === r.label &&
      Math.abs((Date.parse(r.end) - Date.parse(row.end)) / 86400000 - 365) < 16,
  );
  const fields = [
    "sales",
    "profit",
    "profitMargin",
    company.symbol === "JPM"
      ? "interest"
      : Number.isFinite(r.fcf)
        ? "fcf"
        : "ocf",
  ];
  return (
    '<div class="kpis">' +
    fields
      .map((k) => {
        let change = r[k + "Growth"];
        if (
          k === "profitMargin" &&
          prior &&
          !r.breaks &&
          !prior.breaks &&
          !r.amended &&
          !prior.amended &&
          r.commonIncome === prior.commonIncome
        )
          change = r[k] - prior[k];
        if (
          ["interest", "ocf"].includes(k) &&
          prior?.[k] > 0 &&
          Number.isFinite(r[k]) &&
          !r.breaks &&
          !prior.breaks &&
          !r.amended &&
          !prior.amended
        )
          change = (r[k] / prior[k] - 1) * 100;
        return `<section class="panel kpi"><div class="line">${labels[k]}</div>
  <strong>${format(k, r[k])}</strong><div class="row"><div>${delta(change, k === "profitMargin" ? " pp" : "%")} <small>YoY</small></div>${spark(series.slice(-8).map((t) => t[k]))}</div></section>`;
      })
      .join("") +
    "</div>"
  );
}
function performance() {
  const charts = {
    earnings: ["Revenue and earnings", "sales", "profit"],
    cash: ["Cash generation", "ocf", "fcf"],
    margins: ["Profit margins", "profitMargin", "opMargin"],
    bank: ["Bank revenue mix", "interest", "fees"],
  };
  let choices =
    company.symbol === "JPM"
      ? [
          ["earnings", "Income"],
          ["bank", "Mix"],
        ]
      : [
          ["earnings", "Income"],
          ["cash", "Cash flow"],
          ["margins", "Margins"],
        ];
  if (!choices.some((c) => c[0] === state.chart)) state.chart = "earnings";
  const [title, a, b] = charts[state.chart];
  const points = series.slice(-8).map((r) => ({
    label: day(r.end).slice(0, 3) + " ’" + r.end.slice(2, 4),
    title: period(r),
    values: [r[a], r[b]],
  }));
  const selected = [0, 1].filter((j) =>
    points.some((p) => Number.isFinite(p.values[j])),
  );
  const keys = selected.map((j) => labels[[a, b][j]]);
  points.forEach((p) => {
    p.values = selected.map((j) => p.values[j]);
  });
  const margins = state.chart === "margins";
  const formatter = (v, axis) =>
    margins
      ? axis
        ? fmt(v, 1) + "%"
        : pct(v)
      : axis
        ? fmt(v / 1e9, 0) + "B"
        : money(v);
  return `<section class="panel"><div class="row"><h2>${title}</h2><div class="tools">${switcher("chart", choices, state.chart)}</div></div>
 ${plot(title, points, keys, margins ? "line" : "bar", formatter)}
 <div class="row note"><span>${margins ? "Percent of revenue" : "USD billions"} · Fiscal periods by end date</span><a class="link" href="#financials">Statements →</a></div></section>`;
}
const fundFiling =
  "https://www.sec.gov/Archives/edgar/data/794105/000079410526000385/0000794105-26-000385-index.htm";
const bondSource = (key, title) => {
  const url = key === "fund" ? fundFiling : bonds.sources[key].url;
  return `<a class="link" target="_blank" rel="noopener noreferrer" href="${url}">${title} →</a>`;
};
const coupon = (rate) => rate.toFixed(3).replace(/0$/, "") + "%";

function bondBar(value, limit) {
  // SVG widths work without inline styles under the site's CSP.
  return `<svg class="bondBar" height="12" aria-hidden="true" focusable="false">
   <rect width="100%" height="12" rx="3" fill="#eef3fa"/>
   <rect width="${(100 * value) / limit}%" height="12" rx="3" fill="#386dde"/>
  </svg>`;
}

function notePanel(groups) {
  const month = (d) => day(d + "-01").replace(" 1,", "");
  const max = Math.max(...groups.map((g) => g.principalMillions));
  return `<section class="panel bondPanel" id="bonds">
    <div class="row"><h2>Company bonds</h2>${bondSource("TSLA", "10-Q · Note 8")}</div>
    <p class="sub">Tesla · Non-recourse asset-backed notes</p>
    <div class="row bondLabels"><span>Note group</span><span>Unpaid principal</span></div>
    ${groups
      .map(
        (g) => `<div class="noteGroup">
      <div class="row"><b>${g.type}</b><strong>$${fmt(g.principalMillions, 0)}M</strong></div>
      ${bondBar(g.principalMillions, max)}
      <p class="muted">${g.rates.map(pct).join(" – ")} · Due ${g.maturities.map(month).join(" – ")}</p>
    </div>`,
      )
      .join("")}
    <p class="note bondFoot">Contractual rates and maturities by group · ${day(bonds.asOf)}</p>
  </section>`;
}

function companyBonds() {
  const symbol = company.symbol;
  const record = bonds?.issuers?.[symbol];
  if (!record) {
    return `<section class="panel" id="bonds"><h2>Company bonds</h2>
      <p class="note">Bond data unavailable for ${symbol}. ${filing(company, company.quarterly.at(-1).id, "Check the latest filing")}</p></section>`;
  }
  if (record.groups) return notePanel(record.groups);
  const rows = record.bonds;
  const visible = rows.slice(0, 6);
  const issuer = record.issuer.replace(/\/The$/, "").replace(/\/CT$/, "");
  const affiliate = ["LIN", "SLB"].includes(symbol);
  const count = rows.length;
  const title = count > 6 ? `View all ${count} →` : "Details →";
  const limit = Math.ceil(Math.max(...rows.map((r) => r[1])));
  const restricted = rows.some((r) => r[2]);
  const description = affiliate
    ? `Subsidiary issuer · ${bondSource(symbol, issuer)}`
    : `${issuer} · USD`;
  return `<section class="panel bondPanel" id="bonds" aria-labelledby="bondHeading">
    <div class="row"><h2 id="bondHeading">Company bonds</h2>
      <button class="link bondLink" type="button" id="showBonds" aria-haspopup="dialog">${title}</button>
    </div>
    <p class="sub">${description}</p>
    <div class="row bondLabels"><span>Maturity</span><span>Fixed coupon</span></div>
    <div class="bondRows">${visible
      .map(
        ([maturity, rate, flag]) =>
          `<div class="bondRow"><time datetime="${maturity}">${day(maturity)}${flag ? "*" : ""}</time>${bondBar(rate, limit)}<strong>${coupon(rate)}</strong></div>`,
      )
      .join("")}</div>
    ${visible.some((r) => r[2]) ? "<small>* Restricted security</small>" : ""}
    ${count <= 3 ? `<p class="note bondContext">Vanguard Total Bond Market Index Fund reported ${count === 1 ? "one matching bond" : count + " matching bonds"}. Other issues may be outstanding. Coupons show annual interest as a percentage of face value.</p>` : ""}
    <div class="row note bondFoot"><span>Fund holdings · ${day(bonds.asOf)}</span>${bondSource("fund", "SEC filing")}</div>
    <dialog aria-labelledby="bondTitle" id="bondDetails">
      <div class="row"><h2 id="bondTitle">${symbol} · Company bonds</h2>
        <form method="dialog"><button autofocus>Close</button></form></div>
      <p class="sub">${description}</p>
      <p class="note">${count} fixed-rate USD ${count === 1 ? "bond" : "bonds"} held by Vanguard Total Bond Market Index Fund on ${day(bonds.asOf)}. This sample may omit other issues. Coupons are contractual annual rates and can differ from market yields.</p>
      <div class="scroll" tabindex="0" role="region" aria-label="Bond maturities">
        <table><thead><tr><th>Maturity</th><th>Coupon</th>${restricted ? "<th>Restricted</th>" : ""}</tr></thead>
        <tbody>${rows
          .map(
            ([date, rate, flag]) =>
              `<tr><td>${day(date)}</td><td>${coupon(rate)}</td>${restricted ? `<td>${flag ? "Yes" : "No"}</td>` : ""}</tr>`,
          )
          .join("")}</tbody></table>
      </div>
      <div class="row note">${bondSource("fund", "SEC Form N-PORT")}<a href="bonds.json" download>Download data ↓</a></div>
    </dialog>
  </section>`;
}

function treasuryBars() {
  const current = data.rates.at(-1),
    prev = data.rates.at(-1 - state.lookback);
  const points = data.tenors.map((t, i) => ({
    label: t.replace("MONTH", "M").replace("YEAR", "Y"),
    title: t.replace("MONTH", " month").replace("YEAR", " year"),
    values: [current[i + 1], prev[i + 1]],
  }));
  const two = current[5],
    ten = current[9];
  return `<section class="panel tenorPanel"><h2>U.S. Treasury yields by maturity</h2>
 <div class="rateSummary"><div><small>2-year</small><b>${pct(two)}</b></div><div><small>10-year</small><b>${pct(ten)}</b></div><div><small>10Y − 2Y</small><b>${signed((ten - two) * 100, 0)} bp</b></div></div>
 ${plot("Yield by maturity", points, [day(current[0]), day(prev[0])], "tenor-bars", (value, axis) => (axis ? fmt(value, 0) + "%" : pct(value)))}
 </section>`;
}
function compare() {
  const cols = {
    symbol: "Company",
    end: "Period end",
    sales: "Revenue",
    salesGrowth: "YoY",
    profit: "Net income",
    profitMargin: "Net margin",
    fcf: "Free cash flow",
  };
  const entries = data.issuers
    .filter((c) => !state.industry || c.sector === state.industry)
    .map((c) => ({ ...c, ...c[state.period].at(-1) }))
    .filter((c) =>
      (c.name + " " + c.symbol)
        .toLowerCase()
        .includes(state.query.toLowerCase().trim()),
    );
  const k = state.order;
  entries.sort((a, b) =>
    a[k] == null
      ? b[k] == null
        ? 0
        : 1
      : b[k] == null
        ? -1
        : state.direction *
          (typeof a[k] === "string" ? a[k].localeCompare(b[k]) : a[k] - b[k]),
  );
  $("#results").scrollTop = 0;
  $("#results").innerHTML =
    `<table aria-label="Company comparison"><thead><tr>${Object.entries(cols)
      .map(
        ([key, title]) =>
          `<th ${key === k ? 'aria-sort="' + (state.direction > 0 ? "ascending" : "descending") + '"' : ""}><button data-order="${key}">${title} ${key === k ? (state.direction > 0 ? "↑" : "↓") : "↕"}</button></th>`,
      )
      .join("")}<th>Revenue trend</th></tr></thead>
 <tbody>${entries
   .map(
     (
       c,
     ) => `<tr class="${c.symbol === state.symbol ? "active" : ""}"><td><button class="ticker" data-symbol="${c.symbol}"><b>${c.symbol}</b><span>${c.name}</span></button>${c.lag ? " Delayed" : ""}</td>
 <td>${day(c.end)}</td><td>${money(c.sales)}</td><td>${delta(c.salesGrowth)}</td><td>${money(c.profit)}</td><td>${pct(c.profitMargin)}</td><td>${money(c.fcf)}</td><td>${spark(c[state.period].slice(-8).map((x) => x.sales))}</td></tr>`,
   )
   .join("")}</tbody></table>` +
    (entries.length
      ? ""
      : '<p class="empty">No matches. Clear the filters or try another name or ticker.</p>');
  $("#total").textContent = entries.length + " of " + data.issuers.length;
}
function overview() {
  const sectors = [...new Set(data.issuers.map((c) => c.sector))].sort();
  const options = sectors
    .map((sector) => `<option>${sector}</option>`)
    .join("");

  return (
    header() +
    kpis() +
    `<div class="grid">${performance()}${companyBonds()}</div>
 ${trailingPanel()}
 <section class="panel tablePanel"><div class="row"><div class="label"><h2>Company comparison</h2><span class="pill" id="total"></span></div><div class="tools"><select id="industry" aria-label="Filter by industry"><option value="">All industries</option>${options}</select><input id="filter" type="search" placeholder="Search name or ticker" aria-label="Search companies"><button id="clearFilters">Clear</button></div></div>
 <div class="scroll" id="results"></div><p class="note">Latest available ${state.period === "annual" ? "fiscal year" : "quarter"} per issuer. Select a ticker to inspect its filings. Revenue definitions vary by sector. JPM uses revenue net of interest expense. — indicates unavailable or inapplicable data.</p></section>`
  );
}
function financials() {
  const rows = [...series].reverse();
  const sections = {
    "Income statement": [
      "sales",
      "salesGrowth",
      "gross",
      "grossMargin",
      "op",
      "opMargin",
      "interest",
      "fees",
      "profit",
      "profitGrowth",
      "profitMargin",
      "eps",
    ],
    "Balance sheet": [
      "cash",
      "inventory",
      "currentAssets",
      "assets",
      "currentDebt",
      "currentRatio",
      "debt",
      "liabilities",
      "equity",
      "totalEquity",
      "redeemable",
      "temporaryParent",
      "temporaryTotal",
    ],
    "Cash flow": [
      "ocf",
      "capex",
      "fcf",
      "fcfGrowth",
      "fcfMargin",
      "dividends",
      "buybacks",
    ],
  };
  const values = Object.entries(sections)
    .map(
      ([title, keys]) =>
        `<tr class="group"><th>${title}</th><td colspan="${rows.length}"></td></tr>` +
        keys
          .filter((k) => rows.some((r) => Number.isFinite(r[k])))
          .map(
            (k) =>
              `<tr><td>${labels[k]}</td>${rows.map((r) => `<td>${format(k, r[k])}${r.derived?.includes(k) ? " *" : ""}</td>`).join("")}</tr>`,
          )
          .join(""),
    )
    .join("");
  const warnings = rows.filter((r) => r.breaks || r.amended);
  return (
    header() +
    kpis() +
    `<section class="panel tablePanel"><div class="row"><h2>Financial statements</h2><span class="muted">USD billions except ratios and per-share figures</span></div>
 ${warnings.length ? '<div class="warn">Review flagged periods (†). Original amounts may differ from later disclosures. <a href="#sources">See exceptions</a>.</div>' : ""}
 <div class="scroll"><table><thead><tr><th>Period ended</th>${rows.map((r) => `<th>${period(r)}${r.breaks || r.amended ? " †" : ""}</th>`).join("")}</tr></thead><tbody>${values}
 <tr><td>Filing</td>${rows.map((r) => `<td>${filing(company, r.id, r.form)}${r.priorId ? " / " + filing(company, r.priorId, "Prior") : ""}</td>`).join("")}</tr></tbody></table></div>
 <p class="note">* Calculated by subtracting prior year-to-date amounts within a fiscal year. Q4 EPS is not derived. EPS is as filed and may predate stock splits. — indicates no comparable value. Ratios use unrounded data.</p></section>
 ${disclosures()}
 <section class="panel tablePanel"><div class="row"><h2>Recent SEC filings</h2><a href="${data.sources[company.symbol + "-sub"].url}">Submissions JSON →</a></div>
 <div class="scroll"><table><thead><tr><th>Form</th><th>Period end</th><th>Filed</th><th>Accepted (UTC)</th><th>Accession</th></tr></thead><tbody>${company.filings.map((f) => `<tr><td>${f.form}</td><td>${day(f.end)}</td><td>${day(f.filed)}</td><td>${f.accepted.slice(0, 19).replace("T", " ")}</td><td>${filing(company, f.id, f.id)}</td></tr>`).join("")}</tbody></table></div></section>`
  );
}
function treasury() {
  const last = data.rates.at(-1),
    prior = data.rates.at(-1 - state.lookback);
  return `<div class="row title"><div><h1>Treasury yields</h1><p class="sub">Daily U.S. par yields through ${day(last[0])} · Compare by prior observation count</p></div>
 <div class="tools">${switcher(
   "lookback",
   [
     [1, "1 day"],
     [21, "21 days"],
     [63, "63 days"],
     [252, "252 days"],
   ],
   state.lookback,
 )}<button id="csv">↓ &nbsp;Export CSV</button></div></div>
 <div class="grid"><div>${treasuryBars()}<p class="note">One basis point (bp) is 0.01 percentage points. The spread subtracts the 2-year yield from the 10-year yield. Observations exclude non-publication days.</p></div>
 <section class="panel tablePanel"><div class="scroll"><table><thead><tr><th>Tenor</th><th>Latest</th><th>Prior</th><th>Δ bp</th></tr></thead><tbody>
 ${data.tenors.map((t, i) => `<tr><td>${t.replace("MONTH", "M").replace("YEAR", "Y")}</td><td>${pct(last[i + 1])}</td><td>${pct(prior[i + 1])}</td><td>${prior[i + 1] == null ? "—" : signed(100 * (last[i + 1] - prior[i + 1]), 0)}</td></tr>`).join("")}</tbody></table></div></section></div>
 <section class="panel"><h2>2-year and 10-year yields</h2><p class="sub">Last 24 month ends, using the latest published date for an incomplete month</p>
 ${plot(
   "Yield history",
   Array.from(new Map(data.rates.map((r) => [r[0].slice(0, 7), r])).values())
     .slice(-24)
     .map((r) => ({
       title: day(r[0]),
       label: r[0].slice(5, 7) + "/" + r[0].slice(2, 4),
       values: [r[5], r[9]],
     })),
   ["2-year", "10-year"],
   "line",
   pct,
 )}</section>`;
}
function sources() {
  const exceptions = data.issuers.flatMap((c) =>
    [...c.annual, ...c.quarterly.filter((x) => x.amended)]
      .filter((r) => r.breaks || r.amended)
      .map(
        (r) =>
          `<p><b>${c.symbol} · ${day(r.end)}</b> ${
            r.amended
              ? "An amendment exists. Figures reflect the original filing."
              : Object.entries(r.breaks)
                  .map(
                    ([k, v]) =>
                      labels[k] +
                      ": annual less the four original quarters is " +
                      money(v) +
                      ". Affected growth comparisons are withheld.",
                  )
                  .join(" ")
          } ${filing(c, r.id, r.form)}</p>`,
      ),
  );
  return `<div class="row title"><div><h1>Sources and methods</h1><p class="sub">Snapshot completed ${data.asOf.slice(0, 19).replace("T", " ")} UTC</p></div><a class="download" download href="snapshot.json">↓ &nbsp;Download JSON</a></div>
 <div class="notes"><section class="panel prose"><h2>Coverage</h2>
 <p>${data.issuers.length} selected U.S. issuers. No official index membership, forecasts or recommendations. Company sites are curated links. Opening a chart or company news panel contacts TradingView. External headlines and potentially delayed prices are excluded from the snapshot and downloads. Shares outstanding use a single reported count from the latest financial filing cover page when available. The share date can differ from the statement date. This is a manually refreshed snapshot. Companies have different fiscal calendars.</p>
 <p><a href="https://www.sec.gov/search-filings/edgar-application-programming-interfaces">SEC EDGAR</a> provides consolidated US GAAP facts. The <a href="${data.sources.listing.url}">listing file</a> verifies tickers and CIKs. Submissions provide business addresses, SEC industry codes, the last eight current reports and acceptance times where available. Older records can have filing dates only. This history is unsuitable for point-in-time backtesting.</p>
 ${
   bonds
     ? `<h3>Company bonds</h3>
 <p>${bondSource("fund", "SEC Form N-PORT")} lists the Vanguard Total Bond Market Index Fund’s holdings on ${day(bonds.asOf)}. Overview shows up to six USD fixed-rate bonds per issuer, earliest maturities first. The full sample is available under Details or View all. Bars start at zero and share a scale within each issuer. Coupon rates are contractual. They do not measure market yields. The holdings exclude other issues and can change.</p>
 <p>Subsidiary issuers are identified for ${bondSource("LIN", "Linde")} and ${bondSource("SLB", "SLB")}. ${bondSource("TSLA", "Tesla’s Note 8")} supplies group totals and ranges for its asset-backed notes. <a download href="bonds.json">Download bond data ↓</a></p>`
     : ""
 }
 <p><a href="https://home.treasury.gov/treasury-daily-interest-rate-xml-feed">U.S. Treasury</a> provides ${data.rates.length} daily par yield curves. Download annual XML ${Object.keys(
   data.sources,
 )
   .filter((k) => /^\d{4}$/.test(k))
   .map((k) => `<a href="${data.sources[k].url}">${k}</a>`)
   .join(" · ")}.</p></section>
 <section class="panel prose"><h2>Calculation notes</h2><p>Revenue uses sales from contracts with customers, total revenue for selected issuers, or JPMorgan’s revenue net of interest expense. Tags vary by period. The download includes the tag map, period, accession and raw-source hashes.</p>
 <p>Growth compares the same fiscal period one year earlier, with a positive prior denominator. Margin divides profit or cash flow by revenue. Margin change is in percentage points. The current ratio divides current assets by current liabilities.</p>
 <p>Trailing totals sum the latest four consecutive fiscal quarters. Year-over-year changes compare these with the preceding four. Gaps, delays, amendments and reconciliation issues can suppress results. Return on assets divides trailing net income by the average of assets at the latest quarter end and a year earlier. A dash marks a missing or inapplicable measure.</p>
 <p>Free cash flow is operating cash flow less asset purchases. ${data.issuers
   .filter((c) => c.tags.capex === "PaymentsToAcquireProductiveAssets")
   .map((c) => c.symbol)
   .sort()
   .join(
     ", ",
   )} use productive assets rather than the narrower PP&amp;E tag. Bank FCF is suppressed. Missing cash flow or capital spending leaves free cash flow unavailable. CAT and F use income available to common shareholders, as does TGT for earlier filings marked commonIncome. COST and PEP have longer fourth quarters after three 12-week periods. Industry labels are for navigation only.</p></section></div>
 <section class="panel prose"><h2>Coverage exceptions</h2><p>XOM was excluded after a CIK change. Historical Exxon Mobil and ExxonMobil Holdings filings have not been combined. DUK, NEE, SO and PLD were held out because the retrieved company facts lagged their September 2026 filings.</p>${exceptions.join("")}</section>
 <section class="panel tablePanel"><div class="row"><h2>Filing coverage</h2><span class="muted">Original 10-K and 10-Q filings</span></div><div class="scroll"><table><thead><tr><th>Company</th><th>CIK</th><th>Years</th><th>Quarters</th><th>Latest period</th><th>SEC source</th></tr></thead><tbody>${data.issuers.map((c) => `<tr><td><button class="ticker" data-symbol="${c.symbol}"><b>${c.symbol}</b><span>${c.name}</span></button></td><td>${c.cik}</td><td>${c.annual.length}</td><td>${c.quarterly.length}</td><td>${day(c.quarterly.at(-1).end)} ${c.lag ? "Delayed" : ""}</td><td><a href="${data.sources[c.symbol + "-facts"].url}">Company Facts →</a></td></tr>`).join("")}</tbody></table></div></section>`;
}
function download() {
  const keys = Object.keys(labels);
  const rates = view === "treasury";
  const rows = rates
    ? [["date", ...data.tenors], ...data.rates]
    : [
        [
          "symbol",
          "periodEnd",
          "fiscalPeriod",
          "filed",
          "accession",
          "priorAccession",
          "derivedFields",
          "amendment",
          "reconciliationBreak",
          ...keys,
        ],
        ...series.map((r) => [
          company.symbol,
          r.end,
          r.label,
          r.filed,
          r.id,
          r.priorId,
          r.derived?.join("|"),
          r.amended,
          Boolean(r.breaks),
          ...keys.map((k) => r[k]),
        ]),
      ];
  const csv = rows.map((r) => r.join(",")).join("\r\n");
  const link = document.createElement("a");
  link.href = URL.createObjectURL(
    new Blob([csv], { type: "text/csv;charset=utf-8" }),
  );
  link.download =
    (rates ? "treasury-yields" : company.symbol + "-" + state.period) +
    "-" +
    data.asOf.slice(0, 10) +
    ".csv";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 2000);
}
const views = { overview, financials, treasury, sources };
function render() {
  plots = [];
  view = Object.hasOwn(views, location.hash.slice(1))
    ? location.hash.slice(1)
    : "overview";
  company = data.issuers.find((c) => c.symbol === state.symbol);
  series = company[state.period];
  document.querySelectorAll("nav a").forEach((a) => {
    if (a.hash === "#" + view) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  });
  main.innerHTML = views[view]();
  if (Date.now() - Date.parse(data.asOf) > 7 * 86400000)
    main.insertAdjacentHTML(
      "afterbegin",
      '<p class="warn">Historical snapshot · More than seven days old. Check the source dates.</p>',
    );
  if (view === "overview") {
    const showBonds = $("#showBonds");
    if (showBonds) showBonds.onclick = () => $("#bondDetails").showModal();
    $("#industry").value = state.industry;
    $("#industry").onchange = (e) => {
      state.industry = e.target.value;
      compare();
    };
    $("#clearFilters").onclick = () => {
      state.industry = state.query = "";
      $("#industry").value = $("#filter").value = "";
      compare();
    };
    $("#filter").value = state.query;
    $("#filter").oninput = (e) => {
      state.query = e.target.value;
      compare();
    };
    compare();
  }
  if ($("#company"))
    $("#company").onchange = (e) => {
      state.symbol = e.target.value;
      render();
    };
  for (const kind of ["stock", "news"]) {
    const el = document.getElementById(kind);
    if (el) el.onclick = () => toggleWidget(kind);
  }
  if ($("#csv")) $("#csv").onclick = download;
  plots.forEach(draw);
}
main.onclick = (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  const d = b.dataset;
  if (d.order) {
    state.direction =
      state.order === d.order
        ? -state.direction
        : d.order === "symbol"
          ? 1
          : -1;
    state.order = d.order;
    compare();
    return;
  }
  if (d.symbol) {
    state.symbol = d.symbol;
    if (view === "sources") location.hash = "financials";
    else {
      render();
      window.scrollTo(0, 0);
    }
    return;
  }
  for (const key of ["period", "chart", "lookback"]) {
    if (d[key]) {
      state[key] = key === "lookback" ? Number(d[key]) : d[key];
      render();
      return;
    }
  }
};
async function loadJSON(file) {
  const response = await fetch(file, { cache: "no-cache" });
  if (!response.ok) throw Error("Snapshot unavailable");
  return response.json();
}
// A missing bond file must never take the financial statements offline.
Promise.all([
  loadJSON("snapshot.json"),
  loadJSON("bonds.json").catch(() => null),
])
  .then(([payload, debt]) => {
    data = payload;
    bonds = debt;
    $("#stamp").textContent = "Snapshot · " + day(data.asOf);
    render();
    window.onhashchange = () => {
      render();
      window.scrollTo(0, 0);
    };
    window.addEventListener("resize", () => plots.forEach(draw));
  })
  .catch((error) => {
    console.error(error);
    main.innerHTML =
      '<p class="warn">The snapshot could not be loaded. Reload the page or check the <a href="snapshot.json">data file</a>.</p>';
  });
