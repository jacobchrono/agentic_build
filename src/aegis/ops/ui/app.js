"use strict";
const $ = (s) => document.querySelector(s);
const safe = (v) =>
  String(v ?? "—").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const missing = "Unavailable";
const num = (n) => (Number.isFinite(n) ? n.toLocaleString("en-US") : missing);
const usd = (v) =>
  Number.isFinite(v) ? "$" + (v / 1e6).toFixed(v ? 6 : 2) : missing;
const time = (v) =>
  Number.isFinite(v)
    ? new Date(1000 * v).toISOString().slice(0, 19).replace("T", " ")
    : missing;
const sum = (list, k) => list.reduce((n, u) => n + u[k], 0);
const title = (t) =>
  t ? t[0].toUpperCase() + t.slice(1).replaceAll("_", " ") : missing;
const pretty = (v) =>
  `<pre>${safe(JSON.stringify(v, null, 2) ?? missing)}</pre>`;
const detail = (k, v) =>
  `<details><summary>${safe(k)}</summary>${pretty(v)}</details>`;
const empty = (t) => `<p class="empty">${safe(t)}</p>`;
const card = (heading, body, action = "") =>
  `<section class="card"><div class="flex bar"><h2>${safe(heading)}</h2>${action}</div>${body}</section>`;
const table = (headers, rows) =>
  rows.length
    ? `<div class="scroll"><table><thead><tr>${headers.map((k) => `<th scope="col">${safe(k)}</th>`).join("")}</tr></thead><tbody>${rows.map((row) => `<tr>${row.map((s) => `<td>${s}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`
    : empty("No matching records.");
const icons = {
  overview: "M3 3h7v8H3zM14 3h7v5h-7zM3 15h7v6H3zM14 12h7v9h-7z",
  agents:
    "M15 20v-2a4 4 0 0 0-4-4H7a4 4 0 0 0-4 4v2 M9 10a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7 M16 4a3 3 0 0 1 0 6M18 14q4 1 3 6",
  workflow: "M4 3h6v5H4zM14 16h6v5h-6zM7 8v8q0 2 2 2h5M14 5h4v5m-4-1 4 1 1-4",
  timeline: "M3 12h4l3-8 4 16 3-8h4",
  evidence:
    "M15 17H4V3h11l4 4v3M8 8h5M8 12h2M16 19a4 4 0 1 0 0-8 4 4 0 0 0 0 8M19 18l3 3",
  committee: "M12 3v18M5 21h14M3 6h18M6 6l-4 8q4 4 8 0zM18 6l-4 8q4 4 8 0z",
  resources: "M3 20h18M5 16v-5M12 16V4M19 16V8",
  archive: "M3 4h18v4H3zM5 8v12h14V8M10 12h4",
  lock: "M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3M12 15v2",
  menu: "M3 6h18M3 12h18M3 18h18",
  refresh: "M20 11a8 8 0 1 0-2 6M20 4v7h-7",
  done: "M21 12a9 9 0 1 1-9-9q2 0 4 1M8 11l4 4 9-10",
  blocked: "M3 12a9 9 0 1 0 18 0 9 9 0 1 0-18 0M6 6l12 12",
  pending: "M3 12a9 9 0 1 0 18 0 9 9 0 1 0-18 0M12 7v5l4 2",
  spend: "M12 2v20M17 6H9a3 3 0 0 0 0 6h6a3 3 0 0 1 0 6H7",
  down: "M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5",
  failure: "M12 3 2 20h20zM12 9v4m0 3v.2",
  arrow: "M5 12h14m-5-5 5 5-5 5",
  search: "M10 17a7 7 0 1 0 0-14 7 7 0 1 0 0 14M15 15l6 6",
};
const icon = (k) =>
  `<svg aria-hidden="true" viewBox="0 0 24 24" class="icon"><path d="${icons[k]}"/></svg>`;
const views = {
  overview: ["Overview", "Executive overview", overview],
  agents: ["Agent directory", "Agent directory", directory],
  workflow: ["Workflow", "Research workflow", workflow],
  timeline: ["Activity timeline", "Activity timeline", timeline],
  evidence: ["Evidence", "Evidence explorer", evidence],
  committee: ["Committee", "Investment committee", committee],
  resources: ["Resources", "Resource management", resources],
  archive: ["Archive", "Research archive", archive],
};
const labels = {
  blocked: "Blocked",
  pending: "Pending approval",
  reviewed: "Reviewed",
  active: "Active lease",
  expired: "Lease expired",
  waiting: "Waiting",
  demo: "Demo draft",
  done: "Completed",
  failed: "Failed",
  queued: "Queued",
  cancelled: "Cancelled",
  unavailable: "Unavailable",
  pass: "Pass",
  veto: "Veto",
};
const badge = (k) =>
  `<span class="badge ${Object.hasOwn(labels, k) ? k : ""}">${safe(Object.hasOwn(labels, k) ? labels[k] : k)}</span>`;
const option = (v, label) =>
  `<option value="${safe(v)}">${safe(label)}</option>`;
const select = (id, label, options) =>
  `<select id="${id}" aria-label="${label}">${options}</select>`;
const search = (label) =>
  `<label class="search">${icon("search")}<input type="search" aria-label="${label}" placeholder="${label}"></label>`;
const go = (v, label, id = "", task = "") =>
  `<button class="link" data-view="${v}" data-id="${safe(id)}" data-task="${safe(task)}">${safe(label)}</button>`;
const base = (id) => "/api/runs/" + encodeURIComponent(id);
const report = (r) =>
  r.reconciled && (r.state !== "reviewed" || r.review)
    ? `<a class="link" href="${base(r.id)}/report">${icon("down")} Report</a>`
    : "";
const taskLink = (t, r = brief) =>
  go("workflow", "#" + t.id + " " + title(t.stage), r.id, t.id);
const demo = () => $("#scope").value === "demo";
const selectedView = () => !["overview", "archive", "agents"].includes(view);
const runName = (r) => r.symbol + " · " + title(r.kind);
const mode = (r) =>
  r.offline
    ? "Offline demo"
    : ["failed", "reviewed", "draft"].includes(r.state)
      ? "Historical"
      : r.status === "active"
        ? "Live lease"
        : "Queue";
const filterText = (value) =>
  String(value)
    .toLowerCase()
    .includes($(".search input").value.trim().toLowerCase());
const metric = (k, v, i, c = "", hint = "") =>
  `<div class="stat ${c}"><div class="flex">${safe(k)}${icon(i)}</div><strong>${safe(v)}</strong>${hint ? `<small>${safe(hint)}</small>` : ""}</div>`;
let view = "overview",
  snapshot,
  runs = [],
  selected,
  chosen,
  run,
  brief,
  inspection,
  agent,
  revision = 0,
  priorKey;

function outcomeChart(completed) {
  const groups = ["blocked", "pending", "reviewed", "demo"].map((status) => [
    status,
    completed.filter((r) => r.status === status).length,
  ]);
  let arc = "",
    offset = 0;
  for (const [status, n] of groups) {
    if (!n) continue;
    const size = (n / completed.length) * 100;
    arc += `<circle class="${status}" cx="55" cy="55" r="46" pathLength="100" stroke-dasharray="${size} 100" stroke-dashoffset="${-offset}"/>`;
    offset += size;
  }
  return `<div class="outcomes"><div class="ring">
  <svg viewBox="0 0 110 110" aria-hidden="true"><circle cx="55" cy="55" r="46"/>${arc}</svg>
  <div><strong>${num(completed.length)}</strong><small>Drafts</small></div></div>
  <div class="legend">${groups
    .filter(([k]) => k !== "demo" || demo())
    .map(
      ([k, n]) => `<div class="${k}"><i></i>${labels[k]}<b>${num(n)}</b></div>`,
    )
    .join("")}</div></div>`;
}

function assignments(list, archiveMode = false) {
  return table(
    archiveMode
      ? ["Assignment", "Submitted · UTC", "Review", "Records", "Downloads"]
      : ["Assignment", "Submitted · UTC", "Status", "Tasks done", ""],
    list.map((r) => [
      `${go(archiveMode ? "committee" : "workflow", runName(r), r.id)}<small>${safe(mode(r))} · ${safe(r.id.slice(0, 8))}</small>`,
      `${time(r.created).slice(0, 10)}<small>${time(r.created).slice(11)}</small>`,
      badge(r.status) +
        (r.review && r.status !== "reviewed"
          ? "<small>Prior human review</small>"
          : ""),
      ...(archiveMode
        ? [
            `<div class="actions">${go("committee", "Evaluation", r.id)}${go("evidence", "Evidence", r.id)}</div>`,
            `<div class="actions">${report(r)}<a class="link" href="${base(r.id)}/trace">${icon("down")} Trace</a></div>`,
          ]
        : [
            num(r.tasks.filter((t) => t.status === "done").length) +
              " / " +
              num(r.tasks.length),
            go("workflow", "Open →", r.id),
          ]),
    ]),
  );
}

function overview() {
  const count = (k) => runs.filter((r) => r.status === k).length;
  const completed = runs.filter((r) => ["reviewed", "draft"].includes(r.state));
  const pending = runs.filter((r) => r.status === "pending");
  const failures = runs
    .filter((r) => r.failure)
    .sort((a, b) => b.failure.at - a.failure.at);
  const live = count("active");
  const held = sum(runs, "reserved");
  const estimate = sum(runs, "estimate");
  const queue = count("waiting") + count("queued");
  const review = runs.filter(
    (r) => r.issues.length || r.status === "pending" || r.status === "expired",
  );
  const lines = review
    .sort(
      (a, b) => Number(b.status === "pending") - Number(a.status === "pending"),
    )
    .slice(0, 5)
    .map(
      (r) =>
        `<div class="item"><div>${go("committee", runName(r), r.id)}<small>${safe(r.issues[0] || (r.status === "expired" ? "Lease expired" : "Awaiting human review"))}</small></div>${badge(r.status)}</div>`,
    )
    .join("");
  const latest = failures
    .slice(0, 5)
    .map(
      (
        r,
      ) => `<div class="item"><div>${go("timeline", runName(r), r.id, r.failure.task)}
     <small>${time(r.failure.at)} UTC · #${r.failure.task} · ${safe(r.failure.type)}</small></div>
     <b>${safe(r.failure.detail.error)}</b></div>`,
    )
    .join("");
  $("#content").innerHTML = `<div class="stats">
    ${metric("Active", num(live), "timeline", "blue", queue + " in queue")}
    ${metric("Completed", num(completed.length), "done", "green", "Includes blocked drafts")}
    ${metric("Blocked", num(count("blocked") + count("expired")), "blocked", "red", count("expired") + " expired leases")}
    ${metric("Pending approval", num(pending.length), "pending", "amber", "Human review")}
    ${metric(demo() ? "Demo usage" : "API estimate", sum(runs, "receipts") ? usd(estimate) : "—", "spend", "green", runs.length ? usd(held) + " reserved" : "No receipts")}
    </div>
    <div class="layout">
      <div class="stack">
       ${card(
         "Research assignments",
         `<div class="filters">${search("Search assignments")}
         ${select("filter", "Assignment status", option("", "All statuses") + [...new Set(runs.map((r) => r.status))].map((k) => option(k, labels[k])).join(""))}</div><div id="list"></div><div id="pages" class="flex"></div>`,
         `<span class="count">${runs.length} total</span>`,
       )}
       ${card("Recent failures", latest || empty("No failed attempts or retries recorded."), icon("failure"))}
      </div>
      <div class="stack">
       ${card("Review outcomes", outcomeChart(completed), go("archive", "Archive →"))}
       ${card("Needs attention", lines || empty("No pending approvals, blocked reviews or expired leases."), `<span class="count">${review.length}</span>`)}
       ${card("Research expenditure", `<div class="body">${moneyRows(runs)}</div>`)}
      </div>
    </div>`;
  listFilter(runs, false);
}

function listFilter(source, isArchive) {
  let page = 0;
  function update() {
    const list = source.filter(
      (r) =>
        (!$("#filter").value || r.status === $("#filter").value) &&
        filterText([runName(r), r.id, r.model, r.provider, r.status].join(" ")),
    );
    const start = page * 8;
    $("#list").innerHTML = source.length
      ? assignments(list.slice(start, start + 8), isArchive)
      : empty(
          isArchive
            ? "No completed drafts in this source. Failed attempts remain in Overview."
            : "No assignments in this source. Submit research through the private operator CLI.",
        );
    $("#pages").innerHTML = list.length
      ? `<small>${start + 1}–${Math.min(list.length, start + 8)} of ${list.length} assignments</small>${list.length > 8 ? `<div class="row"><button id="prev" ${page ? "" : "disabled"}>Previous</button><button id="next" ${start + 8 >= list.length ? "disabled" : ""}>Next</button></div>` : ""}`
      : "";
    if ($("#prev")) {
      $("#prev").onclick = () => {
        page--;
        update();
      };
      $("#next").onclick = () => {
        page++;
        update();
      };
    }
  }
  $(".search input").oninput = $("#filter").onchange = () => {
    page = 0;
    update();
  };
  update();
}
function archive() {
  const closed = runs.filter((r) => ["draft", "reviewed"].includes(r.state));
  $("#content").innerHTML = card(
    "Completed research",
    `<div class="filters">${search("Search ticker, model or run ID")}
  ${select("filter", "Review status", option("", "All reviews") + ["reviewed", "blocked", "pending", "demo"].map((k) => option(k, labels[k])).join(""))}</div>
  <div id="list"></div><div id="pages" class="flex"></div><p class="note">Private traces include raw model responses, evidence and review flags. Reports require a reconciled execution trace. Current checks can block a previously reviewed draft. Historical review details remain in Evaluation.</p>`,
    `<span class="count">${closed.length} drafts</span>`,
  );
  listFilter(closed, true);
}

const unique = (list) => [...new Set(list)];
const models = (t) =>
  t.requested_models.length ? t.requested_models : [t.assigned_model];
const tokens = (t) => (t.receipts ? num(t.input + t.output) : "—");
const human = () =>
  brief.review
    ? `<b>Human review recorded</b><p>${safe(brief.review.reviewer)} · ${time(brief.review.at)} UTC</p><small>Reviewed digest · ${safe(brief.review.sha256)}</small>`
    : `<b>${brief.status === "pending" ? "Awaiting human review" : brief.status === "blocked" ? "Review blocked" : "No approval recorded"}</b><p>${brief.offline ? "Offline demonstration. No operational approval." : "Only a human operator can approve an eligible draft by exact hash in the private CLI."}</p>`;

function directory() {
  const tasks = runs.flatMap((r) =>
    r.tasks.map((t) => ({ ...t, assignment: r })),
  );
  const roles = unique(tasks.map((t) => t.agent)).sort();
  if (!roles.length) {
    $("#content").innerHTML = card(
      "Recorded agents",
      empty("No assigned roles in this source."),
    );
    return;
  }
  if (!roles.includes(agent)) agent = roles[0];
  $("#content").innerHTML = `<div class="layout directory">
    ${card("Recorded agents", `<div id="roles"></div>`, `<span class="count">${roles.length} roles</span>`)}
    <div id="agent" class="stack"></div></div>`;
  const status = (items) =>
    ["active", "expired", "queued"].find((k) =>
      items.some((t) => t.status === k),
    ) || "No open tasks";
  const render = () => {
    $("#roles").innerHTML = roles
      .map((name, i) => {
        const all = tasks.filter((t) => t.agent === name);
        return `<button data-role="${i}" aria-pressed="${agent === name}"><span class="monogram">${safe(name.slice(0, 2).toUpperCase())}</span><span>${safe(name)}<small>${all.length} assigned · ${all.filter((t) => t.status === "done").length} done</small></span>${badge(status(all))}</button>`;
      })
      .join("");
    const all = tasks.filter((t) => t.agent === agent);
    const decisions = all.filter((t) => t.decision);
    const flags = all.flatMap((t) => t.flags);
    $("#agent").innerHTML =
      card(
        agent,
        `<div class="body"><div class="values">${fields([
          [
            "Assigned models",
            unique(all.map((t) => t.assigned_model)).join(", "),
          ],
          [
            "Requested models",
            unique(all.flatMap((t) => t.requested_models)).join(", ") ||
              missing,
          ],
          [
            "Tasks completed",
            all.filter((t) => t.status === "done").length + " / " + all.length,
          ],
          ["Tool calls", sum(all, "tools")],
          [
            "Input / output tokens",
            sum(all, "receipts")
              ? num(sum(all, "input")) + " / " + num(sum(all, "output"))
              : missing,
          ],
          [
            "Estimate / reserved",
            (sum(all, "receipts") ? usd(sum(all, "estimate")) : missing) +
              " / " +
              usd(sum(all, "reserved")),
          ],
        ])}</div></div>`,
        badge(status(all)),
      ) +
      card(
        "Evaluation record",
        `<div class="body">
    ${decisions.map((t) => `<p>${taskLink(t, t.assignment)} ${badge(t.decision)}</p>`).join("")}
    ${flags.map((f) => `<p class="warning">${safe(f)}</p>`).join("")}
    ${!decisions.length && !flags.length ? "<p>No review vote or evidence flag recorded.</p>" : ""}
    <small>Individual performance scores are unavailable. Review votes concern the assignment.</small></div>`,
      ) +
      card(
        "Task history",
        table(
          ["Assignment", "Task", "Status", "Model", "Tokens", "Evaluation"],
          all.map((t) => [
            safe(runName(t.assignment)) +
              `<small>${time(t.assignment.created)} UTC</small>`,
            taskLink(t, t.assignment),
            badge(t.status),
            safe(models(t).join(", ")),
            tokens(t),
            go(
              "committee",
              t.flags.length
                ? t.flags.length + " flags"
                : t.decision || "Review",
              t.assignment.id,
            ),
          ]),
        ),
      );
  };
  $("#roles").onclick = (e) => {
    const btn = e.target.closest("[data-role]");
    if (btn) {
      agent = roles[btn.dataset.role];
      render();
      $("[data-role='" + btn.dataset.role + "']").focus({
        preventScroll: true,
      });
    }
  };
  render();
}
function fields(rows) {
  return rows
    .map(
      ([k, v]) =>
        `<div><small>${safe(k)}</small><b>${safe(v ?? missing)}</b></div>`,
    )
    .join("");
}
const info = (t) => brief.tasks.find((x) => x.id === t.id);
const byID = (id) => run.tasks.find((t) => t.id === id);
const taskEvents = (t) => run.events.filter((e) => e.task === t.id);
const disagreements = (t) => t.result?.disagrees_with || [];
const rawText = (row) =>
  row?.conclusion ||
  row?.thesis ||
  row?.reason ||
  row?.rationale ||
  row?.question;
function statement(t) {
  const row = t.result;
  if (!row) return "<small>No output recorded.</small>";
  const desc = info(t);
  if (
    desc.flags.length ||
    (row.citation && !desc.citation_matches) ||
    (run.artifact && !brief.reconciled)
  )
    return `<p class="warning">Interpretation withheld. ${safe(desc.flags.join(" · ") || "Evidence or trace could not be reconciled.")}</p>`;
  return `<p>${safe(rawText(row) || missing)}</p>${row.invalidation ? `<small>Invalidation · ${safe(row.invalidation)}</small>` : ""}`;
}
function citation(t) {
  const desc = info(t);
  const ref = t.result?.citation;
  if (!ref) return "<small>No citation recorded.</small>";
  return `<div class="ref">${go("evidence", ref.evidence_id, run.id, t.id)}
    ${desc.citation_matches ? `<span>${safe(ref.kind)} · ${safe(ref.value)}</span>` : badge("Unconfirmed citation")}</div>`;
}
function workflow() {
  const done = brief.tasks.filter((t) => t.status === "done").length;
  $("#content").innerHTML = `<div class="layout flow">
 ${card(
   "Task handoffs",
   `<div id="graph">${run.tasks
     .map((t) => {
       const s = info(t);
       const parent = byID(t.parent);
       const calls = taskEvents(t)
         .filter((e) => e.type === "tool_call")
         .map((e) => e.detail.name);
       const marks = [
         ...calls,
         ...disagreements(t).map((x) => "Disputes " + x),
       ];
       if (t.stage === "reconsider" && t.result?.delegate)
         marks.push("Revision request");
       if (s.flags.length) marks.push("Flagged");
       const veto =
         t.result?.decision === "veto" ||
         taskEvents(t).some((e) => e.type === "veto") ||
         t.result?.vetoes?.length;
       if (veto) marks.push("Veto");
       if (t.result?.decision === "pass") marks.push("Pass");
       return `<button class="node" data-task-id="${t.id}"><span class="origin">${parent ? `#${parent.id} ${safe(parent.agent)} ${icon("arrow")}` : "Origin"}</span>
    <span><b>#${t.id} ${safe(t.agent)}</b><small>${safe(title(t.stage))}</small>
    ${marks.length ? `<span class="tags">${marks.map((k) => `<span>${safe(k)}</span>`).join("")}</span>` : ""}</span>${badge(s.status)}</button>`;
     })
     .join("")}</div><div class="body gate">${human()}</div>`,
   `<span class="count">${done} / ${run.tasks.length} done</span>`,
 )}
 <div id="inspector" tabindex="-1"></div></div>`;
  function inspect(t) {
    if (!t) return;
    chosen = t.id;
    document
      .querySelectorAll(".node")
      .forEach((n) =>
        n.setAttribute("aria-pressed", Number(n.dataset.taskId) === t.id),
      );
    const log = taskEvents(t);
    const messages = log.filter((e) =>
      [
        "failed",
        "retry",
        "veto",
        "delegation_skipped",
        "evidence_flags",
      ].includes(e.type),
    );
    const children = run.tasks.filter((c) => c.parent === t.id);
    const tools = log.filter((e) => e.type === "tool_result");
    $("#inspector").innerHTML = card(
      "#" + t.id + " · " + t.agent,
      `<div class="body">
     <div class="values">${fields([
       ["Stage", title(t.stage)],
       ["Attempt", t.attempt],
       ["Model", models(info(t)).join(", ")],
       ["Tool calls", info(t).tools],
     ])}</div>
     ${children.length ? `<h3>Delegated to</h3>${children.map((c) => taskLink(c)).join(" · ")}` : ""}
     <h3>Recorded output</h3>${statement(t)}${citation(t)}
     ${messages.map((e) => `<p class="warning">${safe(title(e.type))} · ${safe(e.detail.error || e.detail.reason || e.detail.issues?.join(" · ") || e.detail.reasons?.join(" · "))}</p>`).join("")}
     ${tools.map((e) => detail("Tool · " + e.detail.name, e.detail.value)).join("")}
     ${detail("Assignment", t.request)}${detail("Raw result · unverified", t.result)}
     <div class="actions">${go("timeline", log.length + " task events →", run.id, t.id)}${go("committee", "Review →", run.id)}</div>
    </div>`,
      badge(info(t).status),
    );
  }
  $("#graph").onclick = (e) => {
    const n = e.target.closest(".node");
    if (n) {
      inspect(byID(+n.dataset.taskId));
      if (innerWidth <= 900) $("#inspector").focus();
    }
  };
  inspect(
    byID(chosen) ||
      run.tasks.find((t) => t.state === "active") ||
      run.tasks.at(-1),
  );
}

function timeline() {
  const events = [...run.events].sort((a, b) => a.at - b.at || a.id - b.id);
  $("#content").innerHTML = card(
    "Execution log",
    `<div class="filters">
   ${select(
     "type",
     "Event type",
     option("", "All events") +
       unique(events.map((e) => e.type))
         .sort()
         .map((k) => option(k, title(k)))
         .join(""),
   )}
   ${select(
     "actor",
     "Agent",
     option("", "All agents") +
       unique(run.tasks.map((t) => t.agent))
         .sort()
         .map((k) => option(k, k))
         .join(""),
   )}
   ${select("task", "Task", option("", "All tasks") + run.tasks.map((t) => option(t.id, "#" + t.id + " " + t.stage)).join(""))}
   </div><div id="events"></div>`,
    `<small>Oldest first · UTC</small>`,
  );
  if (byID(chosen)) $("#task").value = chosen;
  function render() {
    const list = events.filter(
      (e) =>
        (!$("#type").value || e.type === $("#type").value) &&
        (!$("#actor").value || byID(e.task)?.agent === $("#actor").value) &&
        (!$("#task").value || String(e.task) === $("#task").value),
    );
    $("#events").innerHTML =
      list
        .map((e) => {
          const t = byID(e.task);
          const who =
            e.type === "human_review"
              ? e.detail.reviewer
              : t?.agent || "System";
          const color = ["veto", "failed", "retry", "evidence_flags"].includes(
            e.type,
          )
            ? "failed"
            : ["completed", "human_review", "draft"].includes(e.type)
              ? "done"
              : "";
          return `<details class="event ${color}"><summary><time>${time(e.at)}</time><b>${safe(who)}</b><span>${t ? "#" + t.id + " · " + safe(t.stage) : "Run"}</span><strong>${safe(e.type)}</strong></summary>
       <div class="body"><small>Event #${e.id} · Raw record · Unverified model text</small>${pretty(e.detail)}${t ? taskLink(t) : ""}</div></details>`;
        })
        .join("") || empty("No matching events.");
  }
  $("#type").onchange = $("#actor").onchange = $("#task").onchange = render;
  render();
}

function evidence() {
  const ev = run.evidence;
  const sources = Object.entries(ev.sources || {})
    .map(([k, s]) => {
      let link = safe(k);
      try {
        const u = new URL(s.url);
        if (
          u.protocol === "https:" &&
          ["data.sec.gov", "www.sec.gov", "home.treasury.gov"].includes(
            u.hostname,
          ) &&
          !u.username &&
          !u.password
        )
          link = `<a href="${safe(u.href)}" rel="noopener noreferrer" target="_blank">${safe(k)} →</a>`;
      } catch {
        /* Keep malformed sources as inert text. */
      }
      return `<div class="source">${link}<small>${safe(s.retrieved || missing)}</small>${detail("Source and SHA-256", s)}</div>`;
    })
    .join("");
  const citations = run.tasks.filter((t) => t.result?.citation);
  const results = run.events.filter((e) => e.type === "tool_result");
  $("#content").innerHTML = `<div class="layout"><div class="stack">
 ${card("Material citations", `<div class="filters">${select("citation", "Inspect citation", option("", "All citations") + citations.map((t) => option(t.id, "#" + t.id + " " + t.agent + " · " + t.result.citation.evidence_id)).join(""))}</div><div id="refs"></div>`, `<span class="count">${citations.length} recorded</span>`)}
 ${card(
   "Financial tool responses",
   `<div class="body">${
     results
       .map(
         (
           e,
         ) => `<details id="tool-${e.id}"><summary>#${safe(e.task)} · ${safe(byID(e.task)?.agent)} / ${safe(e.detail.name)} · ${inspection.tool_checks[e.id] ? "Matches packet" : "Unverified"}</summary>
      <small>Event #${e.id} · ${time(e.at)} UTC</small>${pretty(e.detail.value)}${go("timeline", "Inspect calls →", run.id, e.task)}</details>`,
       )
       .join("") || empty("No tool responses recorded.")
   }</div>`,
 )}
 </div><div class="stack">
 ${card("Financial sources", `<div class="body"><small>Snapshot · ${safe(ev.as_of || missing)}</small>${sources || empty("No source references supplied.")}<h3>Packet SHA-256</h3><code>${safe(run.input_hash)}</code></div>`)}
 ${card("Financial inputs", `<div class="body">${detail("Trailing results", ev.ttm)}${detail("Quarterly statements", ev.quarters)}${detail("SEC filings", ev.reports)}${detail("Treasury and shares", { yield: ev.ten_year, date: ev.yield_date, shares: ev.shares })}${detail("Price, risk and forecast tests", ev.price)}</div>`)}
 </div></div>`;
  function render() {
    const target = $("#citation").value;
    $("#refs").innerHTML =
      citations
        .filter((t) => !target || t.id === +target)
        .map((t) => {
          const row = info(t),
            ref = t.result.citation;
          return `<div class="finding"><div class="flex">${taskLink(t)}${badge(row.citation_matches ? "Value matched" : "Unverified")}</div>
     <h3>${safe(ref.evidence_id)}</h3>
     ${row.tool_value ? `<p>Tool value · ${safe(row.tool_value.value)} (${safe(row.tool_value.kind)})</p>` : "<p>No matching tool value.</p>"}
     ${statement(t)}
     ${row.tool_event ? `<button class="link" data-tool="${row.tool_event}">Inspect response #${row.tool_event} →</button>` : ""}
     </div>`;
        })
        .join("") ||
      empty(
        "No structured citations recorded. Inspect individual tool results below.",
      );
  }
  if (citations.some((t) => t.id === chosen)) $("#citation").value = chosen;
  $("#citation").onchange = render;
  $("#refs").onclick = (e) => {
    const b = e.target.closest("[data-tool]");
    if (b) {
      const d = $("#tool-" + b.dataset.tool);
      d.open = true;
      d.querySelector("summary").focus();
    }
  };
  render();
}

function committee() {
  const a = run.artifact,
    ev = run.evidence,
    research = a?.research;
  const stages = Object.fromEntries(run.tasks.map((t) => [t.stage, t]));
  const finding = (t) => `<div class="finding">
    <div class="flex">${taskLink(t)}<small>${safe(t.agent)} · ${safe(t.result.interpretation || "Model text")}</small></div>
    ${statement(t)}${t.result.citation ? citation(t) : ""}</div>`;
  const votes = ["risk", "audit", "compliance"]
    .map((stage) => {
      const t = stages[stage];
      return `<div class="finding"><div class="flex"><b>${title(stage)}</b>${badge(t?.result?.decision || "No vote")}</div>${t?.result ? statement(t) + citation(t) : ""}</div>`;
    })
    .join("");
  const disputes = run.tasks.flatMap((t) =>
    disagreements(t).map(
      (target) =>
        `<div class="finding"><b>${safe(t.agent)}</b> disputes ${stages[target] ? taskLink(stages[target]) : safe(target)}${statement(t)}${citation(t)}</div>`,
    ),
  );
  const revision = stages.revision;
  const proof = inspection.evaluation;
  const votesText = brief.issues.map((i) => `<li>${safe(i)}</li>`).join("");
  const record = brief.reconciled && a;
  const v = record?.metrics?.valuation;
  const t = ev.ttm;
  const cash = (v) =>
    Number.isFinite(v) ? "$" + (v / 1e9).toFixed(2) + "B" : missing;
  const pct = (v) => (Number.isFinite(v) ? v.toFixed(2) + "%" : missing);
  const priceTable = v?.available
    ? table(
        ["Stress", "Base", "Upside", "FCF yield", "Assumed yield"],
        [
          [
            usd(v.stress_usd * 1e6),
            usd(v.base_usd * 1e6),
            usd(v.upside_usd * 1e6),
            pct(v.fcf_yield_pct),
            pct(v.assumed_yield_pct),
          ],
        ],
      ) +
      '<p class="note">Illustrative USD per share. Trailing free cash flow capitalized at the Treasury yield plus two points. Stress cuts cash flow 20% and adds a yield point. Upside adds 10% and subtracts a point. Excludes growth and corporate actions.</p>'
    : empty("Cash yield sensitivity unavailable.");
  $("#content").innerHTML = `<div class="layout"><div class="stack">
  ${card(
    "Committee decision",
    `<div class="body">
   ${
     record
       ? `<div class="flex"><h2>${safe(title(a.decision.stance))}</h2><small>${safe(a.horizon)}</small></div>
     ${statement(stages.decision)}${citation(stages.decision)}<h3>Reporting summary</h3>${statement(stages.report)}`
       : `<p>${a ? "Report withheld pending trace verification." : "No sealed report recorded."}</p>`
   }
   <small>Model interpretations require independent review. No actionable recommendation.</small></div>`,
    report(brief),
  )}
  ${card(
    "Research positions",
    run.tasks
      .filter(
        (t) =>
          t.result &&
          [
            "analysis",
            "specialist",
            "supplement",
            "challenge",
            "revision",
            "assess",
            "follow_up",
            "portfolio",
          ].includes(t.stage),
      )
      .map(finding)
      .join("") || empty("No research positions recorded."),
  )}
  ${card("Disagreements", disputes.length ? `<p class="note">No separate resolution is recorded. Review the dissent alongside the revision.</p>${disputes.join("")}` : empty(research ? "No formal dissent recorded." : "Dissent record unavailable."))}
  ${card(
    "Revision record",
    revision?.result
      ? `<div class="body"><h3>Instruction</h3>${stages.reconsider ? statement(stages.reconsider) : "Unavailable"}
  ${record && research?.revision && !info(revision).flags.length ? `<h3>Change</h3><p>${safe(research.revision.changed)}</p><h3>New evidence</h3>${citation(revision)}<h3>Justification</h3><p>${safe(research.revision.justification)}</p>` : statement(revision)}</div>`
      : empty("No completed revision."),
  )}
  </div><div class="stack">
  ${card("Approval requirements", `<div class="body">${human()}${votesText ? `<ul class="warning">${votesText}</ul>` : ""}</div>`, badge(brief.status))}
  ${card("Risk and oversight", votes)}
  ${card(
    "Trace evaluation",
    `<div class="body">${proof ? `<b>Trace reconciled</b><p>${proof.tasks} tasks · ${proof.tool_calls} tool calls · ${proof.model_responses} model responses</p>` : `<p>${a ? "Reconciliation unavailable or failed." : "No sealed trace."}</p>`}
   <small>Trace checks validate recorded handoffs and receipts. Investment review is separate.</small>
   ${a ? `<h3>Artifact SHA-256</h3><code>${safe(run.artifact_hash)}</code>` : ""}
   ${detail("Evaluation results", proof)}${detail("Risk and evidence controls", a?.metrics?.controls)}</div>`,
  )}
  </div></div>
  ${card("Financial evidence", table(["TTM revenue", "Net margin", "Free cash flow", "Treasury 10Y", "Latest price"], [[cash(t?.sales), pct(t?.profitMargin), cash(t?.fcf), pct(ev.ten_year), ev.price ? safe("$" + ev.price.close + " · " + ev.price.date) : missing]]) + priceTable, go("evidence", "Explore evidence →", run.id))}`;
}

function moneyRows(list) {
  const receipts = sum(list, "receipts"),
    held = sum(list, "open");
  const known =
    list.length > 0 &&
    list.every((r) => r.provider === "local" || r.provider === "mock");
  const cost = demo() ? "Offline demo" : known ? "$0.00" : missing;
  return `<div class="money">${fields([
    ["Actual API charges", cost],
    ["Rate estimate", receipts ? usd(sum(list, "estimate")) : missing],
    ["Reserved", usd(sum(list, "reserved"))],
    [
      "Receipt tokens",
      receipts ? num(sum(list, "input") + sum(list, "output")) : missing,
    ],
    ["Open reservations", held],
  ])}</div><small>Hosted invoices and local compute costs are unavailable.</small>`;
}
function resources() {
  const p = brief.policy;
  const used = brief.input + brief.output;
  const elapsed = Math.max(
    0,
    Math.floor((brief.ended ?? snapshot.as_of) - run.created),
  );
  const reservations = new Map(
    run.events
      .filter((e) => e.type === "reserved")
      .map((e) => [e.detail.id, e.detail.tokens]),
  );
  const rows = [
    ["Tasks", brief.tasks.length, p.max_tasks],
    ["Tools", sum(brief.tasks, "tools"), p.max_tools],
    [
      "Revisions",
      brief.tasks.filter((t) => t.stage === "revision").length,
      p.max_revisions,
    ],
    [
      "Tokens incl. holds",
      brief.reserved_tokens == null ? null : used + brief.reserved_tokens,
      p.max_tokens,
    ],
    ["Elapsed seconds", elapsed, p.max_seconds],
    ["Assignment USD", brief.estimate + brief.reserved, brief.budget, usd],
    ["UTC month USD", snapshot.month_used, snapshot.month_limit, usd],
  ];
  const caps = table(
    ["Limit", "Used", "Cap", "Remaining"],
    rows.map(([label, used, limit, fmt = num]) => [
      label,
      fmt(used),
      fmt(limit),
      Number.isFinite(limit) && Number.isFinite(used)
        ? fmt(Math.max(0, limit - used))
        : missing,
    ]),
  );
  const receipts = run.usage.map((u) => {
    const t = byID(u.task);
    return [
      time(u.at),
      t ? taskLink(t) : "—",
      safe(t?.agent),
      t ? safe(models(info(t)).join(", ")) : "—",
      num(u.inputs),
      num(u.outputs),
      u.settled ? "—" : num(reservations.get(u.id)),
      usd(u.amount),
      u.settled ? "Estimate" : "Reserved",
    ];
  });
  $("#content").innerHTML = `<div class="layout">
  ${card("Execution allowances", caps + `<p class="note">Unused capacity at the last check. Closed assignments cannot resume. The UTC month includes all reservations and estimates in this database. Only the web service’s configured monthly cap is visible.</p>`, badge(brief.ended ? "Closed" : "Snapshot"))}
  ${card(
    "Usage and costs",
    `<div class="body"><b>${safe(run.provider)} / ${safe(run.model)}</b>${moneyRows([brief])}<div class="values">${fields(
      [
        ["Input tokens", brief.receipts ? num(brief.input) : missing],
        ["Output tokens", brief.receipts ? num(brief.output) : missing],
        ["Held tokens", num(brief.reserved_tokens)],
        [
          "Model requests",
          num(run.events.filter((e) => e.type === "model_request").length),
        ],
      ],
    )}</div></div>`,
  )}
 </div>
 ${card(
   "Request receipts",
   table(
     [
       "Reserved · UTC",
       "Task",
       "Agent",
       "Task model",
       "Input",
       "Output",
       "Token hold",
       "USD",
       "Basis",
     ],
     receipts,
   ) +
     '<p class="note">Estimates use configured rates. Unsettled requests hold their reservations. A missing token count is unknown.</p>',
   `<span class="count">${receipts.length} requests</span>`,
 )}`;
}

const nav = $("nav");
nav.innerHTML = Object.entries(views)
  .map(([k, [label]]) => {
    const group = {
      overview: "Workspace",
      workflow: "Assignment",
      archive: "Library",
    }[k];
    return (
      (group ? `<div class="group">${group}</div>` : "") +
      `<button data-view="${k}">${icon(k)}${label}</button>`
    );
  })
  .join("");
$("#refresh").insertAdjacentHTML("afterbegin", icon("refresh"));
$("#download").insertAdjacentHTML("afterbegin", icon("down"));
$(".lock").insertAdjacentHTML("afterbegin", icon("lock"));
$("#menu").innerHTML = icon("menu");
function menu(open) {
  $("#menu").setAttribute("aria-expanded", open);
  $("#sidebar").classList.toggle("show", open);
}
$("#menu").onclick = () => menu(!$("#sidebar").classList.contains("show"));
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") menu(false);
});
async function get(path) {
  const response = await fetch(path, { cache: "no-store" });
  if (!response.ok) throw Error("HTTP " + response.status);
  return response.json();
}

function notice() {
  const broken = snapshot.runs.filter((r) => r.status === "unavailable");
  const warnings = [];
  if (demo())
    warnings.push(
      "Offline demonstrations only. These records come from test executions.",
    );
  if (broken.length)
    warnings.push(
      "Excluded from totals due to integrity errors · " +
        broken.map((r) => r.symbol + " / " + r.id).join(", "),
    );
  $("#alert").hidden = !warnings.length;
  $("#alert").textContent = warnings.join(" ");
}
async function draw(force = false) {
  const seq = ++revision;
  // Preserve the operator's filters as other assignments advance.
  const restore = force && (!selectedView() || run?.id === selected);
  const filters = restore
    ? [
        ...document.querySelectorAll(
          "#content .filters select, #content .filters input",
        ),
      ].map((el) => [
        el.id ? "#" + el.id : ".search input",
        el.value,
        el === document.activeElement,
      ])
    : [];
  const scoped = selectedView();
  const r = runs.find((r) => r.id === selected);
  $("#context").hidden = !scoped || !r;
  if (scoped && r) {
    $("#runs").value = selected;
    $("#download").href = base(selected) + "/trace";
    $("#status").innerHTML =
      badge(r.status) + `<span class="mode">${safe(mode(r))}</span>`;
    if (!inspection || run.id !== selected || force) {
      if (run?.id !== selected)
        $("#content").innerHTML = empty("Reading assignment…");
      try {
        const data = await get(base(selected) + "/inspection");
        if (seq !== revision) return;
        inspection = data;
        run = data.run;
        brief = data.summary;
        $("#status").innerHTML =
          badge(brief.status) +
          `<span class="mode">${safe(mode(brief))}</span>`;
      } catch (error) {
        if (seq === revision) {
          inspection = null;
          $("#content").innerHTML = empty(
            "Assignment unavailable. " + error.message,
          );
        }
        return;
      }
    }
  } else if (scoped) {
    $("#content").innerHTML = card(
      "Assignment required",
      empty("No recorded assignments in this source."),
    );
    return;
  }
  views[view][2]();
  for (const [selector, value, focused] of filters) {
    const el = $(selector);
    if (!el || (el.options && ![...el.options].some((x) => x.value === value)))
      continue;
    el.value = value;
    if (focused) el.focus({ preventScroll: true });
    if (el.onchange) el.onchange();
    else el.oninput?.();
  }
}
function navigate(key, id, task) {
  if (!Object.hasOwn(views, key)) return;
  menu(false);
  view = key;
  if (id) selected = id;
  chosen = task ? Number(task) : null;
  const name = views[key][1];
  $("h1").textContent = name;
  document.title = name + " · Aegis";
  nav
    .querySelectorAll("[data-view]")
    .forEach((b) =>
      b.setAttribute("aria-current", b.dataset.view === key ? "page" : "false"),
    );
  $("h1").focus({ preventScroll: true });
  window.scrollTo(0, 0);
  draw();
}
document.onclick = (e) => {
  const b = e.target.closest("[data-view]");
  if (b) navigate(b.dataset.view, b.dataset.id, b.dataset.task);
  else if (!e.target.closest("#sidebar,#menu")) menu(false);
};
function populate() {
  runs = snapshot.runs.filter((r) => r.offline === demo());
  if (!runs.some((r) => r.id === selected)) {
    selected = (runs.find((r) => r.status === "active") || runs[0])?.id;
    chosen = null;
  }
  $("#runs").replaceChildren(
    ...runs.map(
      (r) =>
        new Option(
          runName(r) + " · " + time(r.created) + " UTC · " + r.id.slice(0, 8),
          r.id,
        ),
    ),
  );
  if (selected) $("#runs").value = selected;
  notice();
}
let updating = false;
async function refresh(force = false) {
  if (updating) return;
  updating = true;
  $("#refresh").disabled = true;
  try {
    const next = await get("/api/overview");
    if (
      !snapshot &&
      next.runs.some((r) => r.offline) &&
      !next.runs.some((r) => r.offline === false)
    )
      $("#scope").value = "demo";
    const key = JSON.stringify([next.runs, next.month_used, next.month_limit]);
    snapshot = next;
    $("#reader").hidden = !next.reader;
    $("#sync").textContent =
      "Checked " +
      time(next.as_of) +
      " UTC · " +
      (demo() ? "Offline records" : "Operational records");
    if (key !== priorKey || force || (!inspection && selectedView())) {
      if (!selectedView()) inspection = null;
      priorKey = key;
      populate();
      await draw(true);
    } else if (view === "resources" && brief && !brief.ended) resources();
    notice();
  } catch (error) {
    ++revision;
    $("#sync").textContent = "Refresh failed · " + error.message;
    $("#alert").textContent =
      "Connection unavailable. Displayed records may be stale.";
    $("#alert").hidden = false;
    if (error.message === "HTTP 401" || error.message === "HTTP 403") {
      snapshot = inspection = run = brief = selected = priorKey = null;
      runs = [];
      $("#runs").replaceChildren();
      $("#context").hidden = true;
      $("#content").replaceChildren();
      $("#alert").textContent =
        "Authentication required. Sign in again to view records.";
    }
  } finally {
    updating = false;
    $("#refresh").disabled = false;
  }
}
$("#scope").onchange = () => {
  if (!snapshot) return;
  selected = inspection = run = brief = agent = null;
  populate();
  $("#sync").textContent =
    "Checked " +
    time(snapshot.as_of) +
    " UTC · " +
    (demo() ? "Offline records" : "Operational records");
  navigate(view);
};
$("#runs").onchange = () => navigate(view, $("#runs").value);
$("#refresh").onclick = () => refresh(true);
nav.querySelector("button").setAttribute("aria-current", "page");
refresh();
setInterval(() => {
  if (!document.hidden) refresh();
}, 15000);
