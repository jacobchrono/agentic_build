"use strict";
const $ = (s) => document.querySelector(s);
const safe = (v) =>
  String(v ?? "—").replace(
    /[&<>"']/g,
    (c) =>
      ({ "<": "&lt;", ">": "&gt;", "&": "&amp;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const pretty = (v) => "<pre>" + safe(JSON.stringify(v, null, 2)) + "</pre>";
const date = (t) =>
  new Date(t * 1000).toISOString().slice(0, 19).replace("T", " ");
const usd = (u) => "$" + (u / 1e6).toFixed(u ? 6 : 2);
const table = (keys, rows) =>
  '<div class="scroll"><table><thead><tr>' +
  keys.map((k) => "<th>" + safe(k) + "</th>").join("") +
  "</tr></thead><tbody>" +
  rows
    .map(
      (row) =>
        "<tr>" + row.map((v) => "<td>" + safe(v) + "</td>").join("") + "</tr>",
    )
    .join("") +
  "</tbody></table></div>";
const detail = (title, v) =>
  "<details><summary>" + safe(title) + "</summary>" + pretty(v) + "</details>";
let runs = [],
  run,
  chosen,
  view = "report",
  pending = false;
const get = async (path) => {
  const r = await fetch(path, { cache: "no-store" });
  if (!r.ok) throw Error("HTTP " + r.status);
  return r.json();
};
function inspect(id) {
  chosen = id;
  const t = run.tasks.find((x) => x.id === id);
  if (!t) return;
  document
    .querySelectorAll(".node")
    .forEach((n) => n.classList.toggle("pick", Number(n.dataset.id) === id));
  $("#taskNo").textContent = "Task " + id;
  const result = t.result ?? {};
  const title =
    result.conclusion || result.thesis || result.question || result.reason;
  const log = run.events.filter((e) => e.task === id);
  const tools = log.filter((e) => e.type === "tool_result");
  const failure = log
    .filter((e) => ["retry", "failed"].includes(e.type))
    .at(-1);
  const from = run.tasks.find((x) => x.id === t.parent);
  $("#inspector").innerHTML =
    '<span class="badge ' +
    (blocked(t) ? "alert" : "") +
    '">' +
    safe(t.agent) +
    " · " +
    safe(t.stage) +
    '</span><p class="muted">' +
    safe(t.state) +
    " · Attempt " +
    t.attempt +
    (from ? " · From " + safe(from.agent) : "") +
    "</p>" +
    (title
      ? "<h3>Recorded output</h3><p>" +
        safe(title) +
        "</p><small>Model text · Verify against the evidence</small>"
      : "") +
    (failure
      ? '<p class="box alert">' + safe(failure.detail.error) + "</p>"
      : "") +
    tools
      .map(
        (e) =>
          "<h3>Tool · " +
          safe(e.detail.name) +
          "</h3>" +
          pretty(e.detail.value),
      )
      .join("") +
    detail("Assignment", t.request) +
    detail("Structured result", t.result) +
    detail("Task events (" + log.length + ")", log);
}
function blocked(t) {
  return (
    ["failed", "cancelled"].includes(t.state) ||
    t.result?.decision === "veto" ||
    t.result?.vetoes?.length
  );
}
function graph() {
  const cols = innerWidth < 590 ? 2 : innerWidth < 1160 ? 3 : 4,
    width = 167,
    height = 76;
  const points = new Map();
  let edges = "",
    nodes = "";
  run.tasks.forEach((t, i) => {
    const row = Math.floor(i / cols),
      col = row % 2 ? cols - 1 - (i % cols) : i % cols;
    const x = col * width + 10,
      y = row * height + 11;
    points.set(t.id, { x, y });
    const prev = points.get(t.parent);
    if (prev) {
      const d =
        prev.y !== y
          ? "M" + (prev.x + 73) + " " + (prev.y + 53) + "V" + (y - 4)
          : prev.x < x
            ? "M" + (prev.x + 146) + " " + (y + 26) + "H" + (x - 4)
            : "M" + prev.x + " " + (y + 26) + "H" + (x + 150);
      edges += '<path class="edge" marker-end="url(#arr)" d="' + d + '"/>';
    }
    const state = blocked(t) ? "failed" : t.state;
    nodes +=
      '<g class="node ' +
      safe(state) +
      '" transform="translate(' +
      x +
      " " +
      y +
      ')" data-id="' +
      t.id +
      '" tabindex="0" role="button" aria-label="' +
      safe(t.agent + " " + t.stage + " " + t.state) +
      '"><rect width="146" height="53" rx="8"/><circle cx="13" cy="18" r="4"/><text x="23" y="23">' +
      safe(t.agent) +
      '</text><text class="sub" x="13" y="41">' +
      safe(t.stage) +
      " · " +
      safe(blocked(t) && t.state === "done" ? "veto" : t.state) +
      "</text></g>";
  });
  $("#graph").innerHTML =
    '<svg viewBox="0 0 ' +
    cols * width +
    " " +
    height * Math.ceil(run.tasks.length / cols) +
    '"><defs><marker id="arr" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto"><path fill="#8fa6bb" d="M0 0L6 3L0 6Z"/></marker></defs>' +
    edges +
    nodes +
    "</svg>";
  for (const n of document.querySelectorAll(".node")) {
    n.onclick = () => inspect(Number(n.dataset.id));
    n.onkeydown = (e) => {
      if (["Enter", " "].includes(e.key)) {
        e.preventDefault();
        n.onclick();
      }
    };
  }
  inspect(chosen ?? run.tasks.at(-1).id);
}
function panel() {
  const a = run.artifact,
    ev = run.evidence;
  let content = "";
  document
    .querySelectorAll("[data-view]")
    .forEach((b) =>
      b.setAttribute("aria-pressed", String(b.dataset.view === view)),
    );
  if (view === "report") {
    if (!a)
      content =
        run.state === "failed"
          ? "No draft generated. See the failed task and execution log."
          : "No draft yet. Research must complete before a report is available.";
    else {
      const issues = run.review_issues;
      const v = a.metrics.valuation;
      const mismatch = issues.some(
        (x) => x.includes("numerical") || x.includes("discrepancy"),
      );
      content =
        '<div class="flex"><h2>' +
        safe(a.symbol) +
        " · " +
        safe(a.kind) +
        ' research</h2><span class="badge ' +
        (issues.length ? "alert" : "") +
        '">' +
        safe(
          issues.length
            ? "Review blocked"
            : run.state === "reviewed"
              ? "Human review recorded"
              : "Draft · Awaiting review",
        ) +
        '</span><a id="reportFile" href="/api/runs/' + safe(run.id) +
        '/report">↓ Private report</a></div>' +
        (issues.length
          ? '<div class="box alert"><b>No actionable recommendation</b><br>' +
            issues.map(safe).join(" · ") +
            "</div>"
          : "") +
        (mismatch
          ? "<p>Model commentary withheld. Inspect the original responses in the execution log.</p>"
          : '<div class="board"><div><h3>' +
            safe(a.decision.stance) +
            " · " +
            safe(a.horizon) +
            "</h3><p>" +
            safe(a.decision.thesis) +
            "</p></div><div><h3>What could change the view</h3><p>" +
            safe(a.decision.invalidation) +
            '</p></div></div><p class="box info">' +
            safe(a.summary) +
            "</p>") +
        "<h3>Verified financial inputs · " +
        safe(ev.quarters.at(-1).end) +
        "</h3>" +
        table(
          ["TTM revenue", "Net margin", "FCF", "Treasury 10Y", "Latest price"],
          [
            [
              cash(ev.ttm.sales),
              pct(ev.ttm.profitMargin),
              cash(ev.ttm.fcf),
              pct(ev.ten_year),
              ev.price
                ? "$" + ev.price.close + " · " + ev.price.date
                : "Unpriced",
            ],
          ],
        ) +
        (v.available
          ? "<h3>Cash yield sensitivity · USD per share</h3>" +
            table(
              ["Stress", "Base", "Upside", "Trailing yield", "Assumed yield"],
              [
                [
                  v.stress_usd,
                  v.base_usd,
                  v.upside_usd,
                  pct(v.fcf_yield_pct),
                  pct(v.assumed_yield_pct),
                ],
              ],
            ) +
            '<p class="note">Illustrative capitalization of trailing FCF per share at Treasury + 2 percentage points. Stress cuts cash flow 20% and adds a yield point. Upside adds 10% and subtracts a yield point. No growth or corporate action adjustments.</p>'
          : '<p class="note">Incomplete valuation inputs. No price target.</p>') +
        '<p class="note">' +
        safe(a.warning) +
        '</p><h3>Evidence record</h3><p class="muted">SHA-256 · ' +
        safe(run.artifact_hash) +
        "</p>" +
        detail("Reported quarter and source IDs", ev.quarters.at(-1)) +
        detail("Risk and evidence checks", a.metrics.controls);
    }
  }
  if (view === "events")
    content = run.events
      .slice()
      .reverse()
      .map((e) =>
        detail(
          date(e.at) +
            " UTC   ·   " +
            (run.tasks.find((t) => t.id === e.task)?.agent ?? "System") +
            "   /   " +
            e.type,
          e.detail,
        ),
      )
      .join("");
  if (view === "evidence") {
    content =
      '<h2>Evidence ledger</h2><p class="note">Snapshot · ' +
      safe(ev.as_of) +
      "</p>";
    for (const [k, ref] of Object.entries(ev.sources))
      content +=
        '<p><a href="' +
        safe(ref.url) +
        '" target="_blank" rel="noopener noreferrer">' +
        safe(k) +
        " →</a> · " +
        safe(ref.retrieved) +
        "</p>" +
        detail("SHA-256", ref.sha256);
    content +=
      detail("Price source and risk inputs", ev.price) +
      detail("Treasury and share count", {
        yield: ev.ten_year,
        date: ev.yield_date,
        shares: ev.shares,
      }) +
      detail("Trailing results", ev.ttm) +
      detail("Quarterly evidence", ev.quarters) +
      detail("SEC filings", ev.reports);
  }
  if (view === "usage")
    content =
      "<p>Per-request receipts · " +
      safe(run.model) +
      " · Run cap " +
      usd(run.budget) +
      '</p><p class="note">API cost estimates use configured rates. Unsettled requests retain the reservation. Local compute is excluded.</p>' +
      table(
        ["UTC", "Agent", "Input", "Output", "Micro-USD", "Status"],
        run.usage.map((u) => [
          date(u.at),
          run.tasks.find((t) => t.id === u.task)?.agent,
          u.inputs,
          u.outputs,
          u.amount,
          u.settled ? "Settled" : "Reserved",
        ]),
      );
  if (view === "history")
    content = table(
      [
        "Started UTC",
        "Company",
        "Mandate",
        "Provider",
        "Model",
        "State",
        "Cost + reserved",
      ],
      runs.map((r) => [
        date(r.created),
        r.symbol,
        r.kind,
        r.provider,
        r.model,
        r.state,
        usd(r.micro_usd),
      ]),
    );
  $("#panel").innerHTML = content;
}
function cash(n) {
  return Number.isFinite(n) ? "$" + (n / 1e9).toFixed(2) + "B" : "—";
}
function pct(v) {
  return Number.isFinite(v) ? v.toFixed(2) + "%" : "—";
}
function draw() {
  $("#content").hidden = false;
  $("#context").textContent =
    run.provider +
    " / " +
    run.model +
    "   ·   " +
    run.state +
    "   ·   " +
    date(run.created) +
    " UTC   ·   Run " +
    run.id.slice(0, 10);
  $("#download").href = "/api/runs/" + run.id + "/trace";
  const tasks = run.tasks,
    sum = (key) => run.usage.reduce((a, i) => a + (i[key] || 0), 0);
  const figures = [
    ["Active agents", tasks.filter((t) => t.state === "active").length],
    ["Queued tasks", tasks.filter((t) => t.state === "queued").length],
    ["Tool calls", run.events.filter((e) => e.type === "tool_call").length],
    [
      "Review flags",
      run.review_issues.length ||
        run.events.filter((e) => e.type === "veto").length,
    ],
    ["Tokens", (sum("inputs") + sum("outputs")).toLocaleString()],
    ["Cost + reserved", usd(sum("amount"))],
  ];
  $("#stats").innerHTML = figures
    .map(
      ([k, v]) =>
        '<div class="stat"><span>' +
        k +
        "</span><strong>" +
        v +
        "</strong></div>",
    )
    .join("");
  $("#progress").textContent =
    tasks.filter((t) => t.state === "done").length +
    " / " +
    tasks.length +
    " tasks complete";
  graph();
  panel();
}
async function refresh() {
  if (pending) return;
  pending = true;
  try {
    const data = await get("/api/runs");
    const select = $("#runs"),
      prior = select.value;
    $("#reader").hidden = !data.reader;
    if (JSON.stringify(data.runs) !== JSON.stringify(runs)) {
      runs = data.runs;
      select.replaceChildren(
        ...runs.map(
          (r) =>
            new Option(
              r.symbol +
                " · " +
                r.kind +
                " · " +
                date(r.created) +
                " · " +
                r.state,
              r.id,
            ),
        ),
      );
      if (runs.some((r) => r.id === prior)) select.value = prior;
    }
    if (!runs.length) {
      $("#sync").textContent =
        "No recorded runs. Submit research with the private operator CLI.";
      $("#content").hidden = true;
      return;
    }
    const next = await get("/api/runs/" + select.value);
    if (next.id !== select.value) return;
    if (run?.id !== next.id) chosen = null;
    if (
      !run ||
      run.id !== next.id ||
      run.events.length !== next.events.length ||
      JSON.stringify(run.review_issues) !== JSON.stringify(next.review_issues)
    ) {
      run = next;
      draw();
    }
    $("#sync").textContent =
      "Last checked " +
      new Date().toISOString().slice(11, 19) +
      " UTC · " +
      runs.length +
      " recorded runs";
  } catch (e) {
    $("#sync").textContent =
      "Unable to refresh. Displayed records may be stale. " + e.message;
  } finally {
    pending = false;
  }
}
$("#runs").onchange = () => {
  view = "report";
  refresh();
};
for (const b of document.querySelectorAll("[data-view]"))
  b.onclick = () => {
    view = b.dataset.view;
    panel();
  };
window.onresize = () => {
  if (run) graph();
};
refresh();
setInterval(refresh, 5000);
